#!/bin/bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Figure 9 (d), (e): 17 host/device configurations, statistics collection off, 4M requests in total (4M/N per host, seeds
# 1000+i), pinned to one core. Order: first repetition of the five profiled configurations, their perf profiles, first
# repetition of the other twelve, then the remaining repetitions of all. Run on an otherwise idle machine.
# usage: run_scaling.sh <REPO> <OUT> [core=2]
set -e
REPO=$(readlink -f "$1"); OUT=$(readlink -f "$2"); CORE=${3:-2}; HERE=$(cd "$(dirname "$0")" && pwd); CFG=$HERE/../configs
BIN=${AE_BIN:-$REPO/build/stand-alone/build_switch/CXL_Universal/bin/CXL_Universal}; REPS=${X2F_REPS:-3}; PROFILE=${X2F_PROFILE:-1}; G=$REPO/../fig9_ablation-scalability/inputs/fig9de_scalability_traces/scripts/gen_trace.py
mkdir -p "$OUT"; T=$OUT/traces
P5=(Aeq_N1_M1_S1_sat Afair_N16_M1_S1_sat Eq_N1_M16_S1_sat C_N16_M16_S1_sat F_N64_M64_S1_sat)
REST=(Afair_N2_M1_S1_sat Afair_N4_M1_S1_sat Afair_N8_M1_S1_sat B_N1_M2_S1_sat B_N1_M4_S1_sat B_N1_M8_S1_sat C_N2_M2_S1_sat C_N4_M4_S1_sat C_N8_M8_S1_sat E_N4_M4_S2_sat E_N8_M8_S2_sat F_N32_M32_S1_sat)
declare -A EXP=([Aeq_N1_M1_S1_sat]=432911104 [Afair_N16_M1_S1_sat]=455069725 [Eq_N1_M16_S1_sat]=401313132 [C_N16_M16_S1_sat]=431333396 [F_N64_M64_S1_sat]=433367744)   # event counts of the reference run
{ echo "machine: $(hostname) | $(lscpu | grep 'Model name' | sed 's/.*: *//') | $(nproc) threads | $(free -g | awk '/Mem/{print $2}') GiB | $(uname -sr)"; echo "compiler: $(c++ --version | head -1)"; echo "build: Release -O3 -DNDEBUG"
  echo "git: $(git -C "$REPO" rev-parse --short=8 HEAD 2>/dev/null || cat "$REPO/GIT_COMMIT" 2>/dev/null)"; echo "cpu_core: $CORE (taskset; SMT sibling $(cat /sys/devices/system/cpu/cpu$CORE/topology/thread_siblings_list))"; echo "governor: $(cat /sys/devices/system/cpu/cpu$CORE/cpufreq/scaling_governor 2>/dev/null)"; echo "total requests per config: 4000000 (4M/N per host)"; echo "start: $(date) $(uptime)"; } > "$OUT/machine.txt"
log() { echo "$(date '+%H:%M:%S') $*" | tee -a "$OUT/progress.log"; }
nof() { echo "$1" | sed -E 's/.*_N([0-9]+)_M.*/\1/'; }
traces() { local c=$1 n; n=$(nof "$c"); local req=$((4000000 / n)); local sp; sp=$(grep -o 'host address span (bytes) = [0-9]*' "$CFG/$c.yaml" | awk '{print $NF}'); mkdir -p "$T/$c"
  for i in $(seq 0 $((n-1))); do [ -f "$T/$c/h$i.trace" ] || python3 "$G" "$T/$c/h$i.trace" "$req" "$sp" $((1000+i)) > /dev/null; done; ls "$T/$c"/h*.trace | sort -V | tr '\n' ' '; }
run() { local c=$1 rep=$2; local R=$OUT/$c/rep$rep; [ -f "$R/run.log" ] && grep -q '^exit=0' "$R/run.log" && return 0; mkdir -p "$R"; local TR; TR=$(traces "$c")
  ( cd "$R" && taskset -c "$CORE" python3 "$HERE/timed_run.py" run.log -- "$BIN" --config "$CFG/$c.yaml" --trace $TR --result bw.txt ) || true
  local ev; ev=$(grep -o 'tasks_executed=[0-9]*' "$R/run.log" | cut -d= -f2); local chk=""; [ -n "${EXP[$c]}" ] && { [ "$ev" = "${EXP[$c]}" ] && chk="(= reference)" || chk="(MISMATCH: reference ${EXP[$c]})"; }
  log "$c rep$rep: events=$ev $chk $(grep -o 'wall_loop_s=[0-9.]*' "$R/run.log") $(grep -o 'wall_real_s=[0-9.]* max_rss_kb=[0-9]*' "$R/run.log") $(grep -o '^exit=[0-9]*' "$R/run.log")"; }
prof() { local c=$1; local R=$OUT/profile_$c; [ -f "$R/report_flat.txt" ] && return 0; mkdir -p "$R"; local TR; TR=$(traces "$c")
  ( cd "$R" && taskset -c "$CORE" perf record -e cycles -F 999 -o perf.data -- "$BIN" --config "$CFG/$c.yaml" --trace $TR --result bw.txt > run.log 2>&1
    perf report -i perf.data --no-children --sort dso,sym --stdio --percent-limit 0 > report_dso_sym.txt 2>/dev/null || true
    perf report -i perf.data --no-children --stdio -g none --percent-limit 0 -F overhead,sample,sym > report_flat.txt 2>/dev/null || true )
  log "profile $c: events=$(grep -o 'tasks_executed=[0-9]*' "$R/run.log" | cut -d= -f2) $(grep -o 'wall_loop_s=[0-9.]*' "$R/run.log") samples=$(grep -m1 -o 'Samples: [0-9KM]*' "$R/report_flat.txt")"; }
for c in "${P5[@]}"; do run "$c" 1; done
[ "$PROFILE" = 1 ] && for c in "${P5[@]}"; do prof "$c"; done
for c in "${REST[@]}"; do run "$c" 1; done
for rep in $(seq 2 "$REPS"); do for c in "${P5[@]}" "${REST[@]}"; do run "$c" $rep; done; done
log "X2F DONE"
