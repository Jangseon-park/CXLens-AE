#!/bin/bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Figure 9 (c): wall time of the bank-level (V0) and the simple (V2a) DRAM model. Runs are sequential, pinned to one core
# and timed with /usr/bin/time -v.  usage: run_cost.sh <REPO> <OUT> [core=2] [reps=10]
# CXL-B, read ratios 0.1-0.9, V0 and V2a, <reps> repetitions each.
set -e
REPO=$(readlink -f "$1"); OUT=$(readlink -f "$2"); CORE=${3:-2}; REPS=${4:-10}; X=$REPO/../fig9_ablation-scalability/inputs/fig9c_dram_model; mkdir -p "$OUT/logs"
B=$REPO/build/stand-alone/build_cost; BIN=${AE_BIN:-$B/CXL_Universal/bin/CXL_Universal}   # AE_BIN: use an existing simulator binary
{ echo "date: $(date)"; echo "host: $(hostname)"; echo "os: $(uname -sr) $(. /etc/os-release; echo $PRETTY_NAME)"; echo "cpu: $(lscpu | grep 'Model name' | sed 's/.*: *//')"; echo "cores: $(nproc) threads"; echo "mem_gb: $(free -g | awk '/Mem/{print $2}')"
  echo "commit: $(cat "$REPO/GIT_COMMIT") (f86f123d + stats_collection knob patch, see patch/)"; echo "stats_collection: false (all measured runs)"; echo "branch: feature/x1_v2a"; echo "variants: V0 V2a"; echo "reps: $REPS"; echo "cpu_core: $CORE (taskset; SMT sibling $(cat /sys/devices/system/cpu/cpu$CORE/topology/thread_siblings_list))"; echo "compiler: $(c++ --version | head -1)"; echo "governor: $(cat /sys/devices/system/cpu/cpu$CORE/cpufreq/scaling_governor 2>/dev/null)"; } > "$OUT/machine.txt"
if [ ! -x "$BIN" ]; then mkdir -p "$B"; (cd "$B" && cmake .. -DCMAKE_BUILD_TYPE=Release > "$OUT/cmake.log" 2>&1 && make -j32 > "$OUT/make.log" 2>&1); fi
[ -x "$BIN" ] || { echo "build failed"; exit 1; }; grep -q -a 'SIM-COST' "$BIN" || { echo "binary lacks [SIM-COST]"; exit 1; }
TR=$REPO/shared_mixed_traces/traces; [ -d "$TR/mixedseq_r0.5" ] || { mkdir -p "$TR" && tar xzf "$TR/../traces_mixedseq.tar.gz" -C "$TR"; }
LT=$OUT/traces; mkdir -p "$LT"
for r in 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 0.9; do [ -s "$LT/long_r$r.txt" ] || python3 "$X/scripts/gen_long_trace.py" "$TR/mixedseq_r$r/mixed_rw_split_${r}_bw100GiB.txt" "$LT/long_r$r.txt" 4 > /dev/null; done
CSV=$OUT/cost_10rep.csv; [ -s "$CSV" ] || echo "variant,device,read_ratio,rep,requests,wall_s,init_s,run_s,events,events_per_s,send,retry,internal,dram_core,dimm_retry,link_retry,peak_rss_mb,bw_gibs,machine,cpu_core" > "$CSV"
unset $(env | grep -o '^CXL_[A-Za-z0-9_]*' || true)
CFGDIR=${CFGDIR:-$REPO/../fig9_ablation-scalability/inputs/fig9c_dram_model_cost/configs}   # stats_collection: false copies of the R11 V0 / X1 V2a wshape configs
one() { local p=$1 r=$2 rep=$3 V=$4; local cfg=$CFGDIR/cfg_${p}_${V}_wshape.yaml
  local L=$OUT/logs/${V}_${p}_r${r}_rep$rep.log; grep -q 'wall_s=' "$L.time" 2>/dev/null && return 0
  ( cd "$OUT/logs" && taskset -c "$CORE" /usr/bin/time -v "$BIN" --config "$cfg" --trace "$LT/long_r$r.txt" --result bw_tmp.txt > "$L" 2> "$L.time" ) || true
  python3 - "$L" "$V" "$p" "$r" "$rep" "$CORE" >> "$CSV" <<'PY'
import re, sys
L, V, p, r, rep, core = sys.argv[1:]
t = open(L, errors="ignore").read() + open(L + ".time", errors="ignore").read()
g = lambda rx, d="nan": (re.search(rx, t).group(1) if re.search(rx, t) else d)
m = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (?:(\d+):)?(\d+):([\d.]+)", t); wall = (int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) if m else float("nan")
rss = int(g(r"Maximum resident set size \(kbytes\): (\d+)", "0")) / 1024
bw = float(g(r"HostTraceUpwardCtrl:: Average bandwidth:\s*([\d.]+)GiB", "nan")) / 1.0737
open(L + ".time", "a").write(f"wall_s={wall:.2f}\n")
print(",".join(map(str, [V, p, r, rep, 1048576, f"{wall:.2f}", g(r"init_s=([\d.]+)"), g(r"run_s=([\d.]+)"), g(r"events=(\d+)"), g(r"events_per_s=(\d+)"), g(r" send=(\d+)"), g(r" retry=(\d+)"), g(r"internal=(\d+)"), g(r"dram_core\(send=\d+ retry=\d+ int=(\d+)"), g(r"dimm_pipe\(send=\d+ retry=(\d+)"), g(r"link\(send=\d+ retry=(\d+)"), round(rss), round(bw, 2), "AMD EPYC 9124", core])))
PY
  echo "$(date '+%H:%M:%S') $V $p r$r rep$rep: $(tail -1 "$CSV" | cut -d, -f6-9 | tr ',' ' ')" >> "$OUT/progress.log"; }
echo "start: $(date)" >> "$OUT/machine.txt"
# knob default check: patched binary + ORIGINAL (stats on) configs, r0.1 once per variant -> events must equal the unpatched f86f123d run (V0 63322518 / V2a 59524286)
if [ -z "${AE_BIN:-}" ]; then mkdir -p "$OUT/identity"; for V in V0 V2a; do cfg=$X/configs/cfg_cxlb_${V}_wshape.yaml; [ "$V" = V0 ] && cfg=$REPO/../fig6_load-latency/inputs/fig6_load_latency/configs/cfg_cxlb_V0_wshape.yaml; ( cd "$OUT/identity" && taskset -c "$CORE" "$BIN" --config "$cfg" --trace "$LT/long_r0.1.txt" --result bw_tmp.txt > "${V}_cxlb_r0.1_statson.log" 2>&1 ); echo "identity $V stats-on: $(grep -o "events=[0-9]*" "$OUT/identity/${V}_cxlb_r0.1_statson.log") $(grep -o "Average bandwidth:\s*[0-9.]*GiB" "$OUT/identity/${V}_cxlb_r0.1_statson.log" | head -1)" >> "$OUT/progress.log"; done; fi
for r in 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 0.9; do for rep in $(seq 1 $REPS); do for V in V0 V2a; do one cxlb $r $rep $V; done; done; done; echo "PHASE1 DONE" >> "$OUT/progress.log"
echo "end: $(date)" >> "$OUT/machine.txt"; echo "V2A COST DONE" >> "$OUT/progress.log"
