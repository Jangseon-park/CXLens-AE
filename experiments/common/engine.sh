#!/usr/bin/env bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Experiment engine: re-runs one paper item with the built simulator and compares the produced data with the
# authors' data in experiments/reference/. Called by the run.py of each experiment folder.
#
# usage: engine.sh <name> [<name> ...]      (engine.sh list prints the names)
#
# Each experiment writes its raw runs to $OUT/<name>/, the data files the plot scripts read to $OUT/data/<same path
# as under experiments/reference/>, and one verdict line per file to $OUT/summary.txt.
set -uo pipefail
source "$(dirname "$0")/common.sh"

rel() { python3 -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$1" "$2"; }

# keep <experiment> <path in artifact> <rerun file> [compare_data.py options]
keep() {
  local name=$1 dst=$2 src=$3; shift 3; local exp=$ARTIFACT/$dst verdict log=$OUT/$name/compare_$(basename "$dst").txt
  [ -f "$src" ] || { verdict="FAIL (not produced: $src)"; echo "$name | $dst | $verdict" | tee -a "$OUT/summary.txt"; return 1; }
  mkdir -p "$(dirname "$OUT/data/$dst")"; cp "$src" "$OUT/data/$dst"
  if cmp -s "$exp" "$src"; then verdict="PASS (byte-identical)"
  elif [[ $dst == *.csv ]] && python3 "$COMMON/tools/compare_data.py" "$exp" "$src" "$@" > "$log" 2>&1; then verdict="PASS (compare_data ${*:---rtol 0})"
  else verdict="FAIL (see $log)"; fi
  echo "$name | $dst | $verdict" | tee -a "$OUT/summary.txt"
  [[ $verdict == PASS* ]]
}

# --- Fig 5: DDR5 model vs. JEDEC at 14 speeds (latency of 3 access patterns, peak throughput).  ~20 s
# Throughput uses the config in fig5_ddr5-jedec/inputs/fig5_ddr5 (DIMM buffer credit budget 32, see the README).
exp_fig5() {
  local D=data/fig5_ddr5
  python3 "$EXP_DIR/fig5_ddr5-jedec/inputs/fig5_ddr5/sweep_mbps_sync_vs_spec.py" --binary "$BIN" --work-dir "$OUT/fig5/sync_latency" -n 1000 > "$OUT/fig5/sync_latency.log" 2>&1
  python3 "$EXP_DIR/fig5_ddr5-jedec/scripts/fig5_throughput.py" "$BIN" "$OUT/fig5/throughput" > "$OUT/fig5/throughput.log" 2>&1; tail -1 "$OUT/fig5/throughput.log"
  keep fig5 $D/comparison.csv         "$OUT/fig5/sync_latency/comparison.csv" --rtol 0 --ignore wall_s
  keep fig5 $D/throughput_vs_spec.csv "$OUT/fig5/throughput/throughput_vs_spec.csv"
}

# --- Fig 6 (a)-(j), Table I idle latency: load-latency curves, CXL-A (cxla) and CXL-B (cxlb).  ~1-2 min
exp_fig6() {
  local H=$EXP_DIR/fig6_load-latency/inputs/fig6_load_latency
  zsh "$H/run_all.sh" "$BIN" "$(rel "$OUT/fig6" "$H")" > "$OUT/fig6/harness.log" 2>&1; tail -2 "$OUT/fig6/harness.log"
  keep fig6 data/fig6_load_latency/cxl_a_combined.csv  "$OUT/fig6/cxl_a/combined.csv"
  keep fig6 data/fig6_load_latency/cxl_b_combined.csv "$OUT/fig6/cxl_b/combined.csv"
}

# --- Fig 6 (k),(l): latency breakdown.  ~10 s
exp_fig6kl() {
  # the 256B rollover-on configuration (K3) must reproduce the fig6 runs of this session field by field
  python3 "$EXP_DIR/fig6_load-latency/inputs/fig6kl_latency_breakdown/scripts/breakdown_run.py" "$OUT/fig6kl" --bin "$BIN" --jobs "$JOBS" --r11-results "$OUT/fig6" > "$OUT/fig6kl/harness.log" 2>&1; tail -1 "$OUT/fig6kl/harness.log"
  keep fig6kl data/fig6kl_latency_breakdown/f8_breakdown.csv   "$OUT/fig6kl/f8_breakdown.csv"
  [ -d "$OUT/fig6/cxl_b/runs/read" ] && keep fig6kl data/fig6kl_latency_breakdown/k3_reproduction.csv "$OUT/fig6kl/k3_reproduction.csv"
}

# --- Fig 7: two hosts on one MH-SLD device (Host1 thread sweep), three devices.  ~1 min
# The harness replays the measured operating points in reference/data/fig7_multi_host/hardware/<device>/cross_host.csv.
exp_fig7() {
  local l rc=0
  for l in mh_a mh_b mh_c; do
    python3 "$EXP_DIR/fig7_multi-host/scripts/fig7_multi_host_sweep.py" -l $l -c "$SIM/input/config/validation/config_${l}_master.yaml" -o "$OUT/fig7/$l" --n-req 30000 --binary "$BIN" > "$OUT/fig7/$l.log" 2>&1
    keep fig7 data/fig7_multi_host/${l}_multihost_sweep.csv "$OUT/fig7/$l/multihost_sweep.csv" || rc=1
  done
  return $rc
}

# --- Fig 8: device behind a CXL switch (thread sweep, read-ratio sweep, 2-host contention).  ~1 min
exp_fig8() {
  local H=$EXP_DIR/fig8_switch/inputs/fig8_switch
  AE_BIN=$BIN zsh "$H/run_all.sh" "$REPO" "$OUT/fig8" > "$OUT/fig8/harness.log" 2>&1; tail -1 "$OUT/fig8/harness.log"
  python3 "$EXP_DIR/fig8_switch/scripts/fig8_read_ratio.py" "$OUT/fig8/cxlsw/wshape" > "$OUT/fig8/read_ratio_sim.csv"
  keep fig8 data/fig8_switch/thread_sweep_combined.csv "$OUT/fig8/cxlsw/cpu_h/combined.csv"
  keep fig8 data/fig8_switch/read_ratio_sim.csv        "$OUT/fig8/read_ratio_sim.csv"
  keep fig8 data/fig8_switch/contention_sim.csv        "$OUT/fig8/contention_w08/contention.csv"
  keep fig8 data/fig8_switch/breakdown_idle_read.txt   "$OUT/fig8/cxlsw/breakdown_idle_read.txt"
}

# --- Fig 9 (a),(b): per-class vs. shared credit pool, read-ratio sweep of the 4-channel devices.  ~2 min
exp_fig9ab() {
  local H=$EXP_DIR/fig9_ablation-scalability/inputs/fig9ab_credit_pool
  AE_BIN=$BIN JOBS=$JOBS zsh "$H/run_all.sh" "$REPO" "$(rel "$OUT/fig9ab" "$H")" > "$OUT/fig9ab/harness.log" 2>&1; tail -4 "$OUT/fig9ab/harness.log"
  keep fig9ab data/fig9ab_credit_pool/ratio_sweep_4ch.csv     "$OUT/fig9ab/ratio_sweep_4ch.csv"
}

# --- Table IV: mixed read/write bandwidth and slot utilization under three memory-controller policies.  ~10 s
# 2 devices x 3 policies x 3 modes; configs and saturation traces in table4_scheduling-policy/inputs/tab4_mc_policy.
exp_tab4() {
  bash "$EXP_DIR/table4_scheduling-policy/inputs/tab4_mc_policy/run_policy.sh" "$BIN" "$OUT/tab4" > "$OUT/tab4/harness.log" 2>&1; tail -1 "$OUT/tab4/harness.log"
  keep tab4 data/tab4_mc_policy/cxl_policy_sweep.csv "$OUT/tab4/cxl_policy_sweep.csv"
}

# --- Table V (+ Table I peak bandwidth): 68B / 256B flit sweep, 96 runs, serial.  ~8 min
# Raw run files only; plot.py re-parses them into flit_bw_runs.csv and rebuilds the table.
exp_tab5() {
  AE_BIN=$BIN AE_FLIT_OUT=$OUT/tab5 python3 "$EXP_DIR/table5_flit-format/inputs/tab5_flit_format/scripts/run_sweep.py" > "$OUT/tab5/harness.log" 2>&1; tail -1 "$OUT/tab5/harness.log"
  local n; n=$(ls "$OUT/tab5/data/raw/runs" 2>/dev/null | wc -l | tr -d ' ')
  echo "tab5 | raw runs $n/96 | $([ "$n" = 96 ] && echo "DONE (checked by plot.py: Table V)" || echo FAIL)" | tee -a "$OUT/summary.txt"
}

# --- Sec. V back-invalidation robustness: 48 runs of the design-test binary.  ~10 min
exp_bi_robust() {
  unpack e9d_kmeans e9d_ycsb_a e9d_ycsb_b e9d_ycsb_c
  local H=$EXP_DIR/table7_bismart-workloads/inputs/tab7_bi_robustness
  ls "$SIM"/input/trace/e9d_*_host0.txt > /dev/null 2>&1 || { echo "bi_robust | input/trace/e9d_* traces missing | FAIL" | tee -a "$OUT/summary.txt"; return 1; }
  [ -x "$DT_BIN" ] || { echo "design-test binary missing: $DT_BIN (run: python3 experiments/build.py)"; return 2; }
  export BIR_ROOT=$SIM BIR_BUILD=$DT_BUILD_DIR BIR_OUT=$OUT/bi_robust BIR_SLIM=1
  rm -f "$OUT"/bi_robust/*.log "$OUT/bi_robust/bi_robust.csv"
  cat "$H/scripts/batch1.txt" "$H/scripts/batch2.txt" | xargs -P "$JOBS" -L 1 "$H/scripts/run_one.sh" > "$OUT/bi_robust/harness.log" 2>&1
  echo "runs ok: $(grep -c 'rc=0' "$OUT/bi_robust/harness.log")/48"
  python3 "$H/scripts/collect.py" > "$OUT/bi_robust/collect.log" 2>&1
  keep bi_robust data/tab7_bi_robustness/bi_robust.csv "$OUT/bi_robust/bi_robust.csv" --rtol 0 --ignore wall_s
  # Table VII = the twelve baseline runs of this sweep
  python3 "$EXP_DIR/table7_bismart-workloads/scripts/tab7_csv.py" "$OUT/bi_robust/bi_robust.csv" "$ARTIFACT/data/shared_bi_package/e10_summary.csv" "$OUT/bi_robust/e10_summary.csv" > /dev/null
  keep bi_robust data/shared_bi_package/e10_summary.csv "$OUT/bi_robust/e10_summary.csv"
  # Sec. V execution-time projection = the same twelve runs through the blocking-core model
  python3 "$EXP_DIR/table7_bismart-workloads/scripts/tab7_perf_projection.py" "$OUT/bi_robust/e10_summary.csv" "$OUT/bi_robust/perf_projection.csv" > /dev/null
  keep bi_robust data/shared_bi_package/perf_projection.csv "$OUT/bi_robust/perf_projection.csv"
}

# dt_run <experiment> <run name> <gtest arguments>: one design-test run in <build>/runs/<run name> (the tests find
# input/ relative to that directory), log without the per-message trace lines in $OUT/<experiment>/<run name>.log
dt_run() {
  local exp=$1 name=$2; shift 2
  mkdir -p "$DT_BUILD_DIR/runs/$name"
  ( cd "$DT_BUILD_DIR/runs/$name" && "$DT_BIN" "$@" 2>&1 | grep -a -v '\[BI-TRACE\]' > "$OUT/$exp/$name.log" )
}

# --- Fig 10 (a): owner re-fetch latency vs. background load, BISnpInv vs. BISnpData.  ~5 s
exp_fig10a() {
  [ -x "$DT_BIN" ] || { echo "design-test binary missing: $DT_BIN (run: python3 experiments/build.py)"; return 2; }
  dt_run fig10a e8 --gtest_filter='DT_BI_E8_Experiment.*'
  python3 "$EXP_DIR/fig10_back-invalidation/scripts/fig10a_csv.py" "$OUT/fig10a/e8.log" "$ARTIFACT/data/fig10_bi_cost/e8a_benefit_vs_load.csv" "$OUT/fig10a/e8a_benefit_vs_load.csv"
  keep fig10a data/fig10_bi_cost/e8a_benefit_vs_load.csv "$OUT/fig10a/e8a_benefit_vs_load.csv"
  keep fig10a data/shared_bi_package/e8a_benefit_vs_load.csv         "$OUT/fig10a/e8a_benefit_vs_load.csv"
}

# --- Fig 10 (b): bystander latency vs. owner re-fetch load, at the knee and at saturation onset.  ~10 s
# The test calibrates the knee spacing itself (highest bystander load under 450 ns with BISnpData).
exp_fig10b() {
  [ -x "$DT_BIN" ] || { echo "design-test binary missing: $DT_BIN (run: python3 experiments/build.py)"; return 2; }
  dt_run fig10b e9b --gtest_filter='DT_BI_E9_Experiment.E9b_RefetchFeedback'
  python3 "$EXP_DIR/fig10_back-invalidation/scripts/fig10b_csv.py" "$OUT/fig10b/e9b.log" "$OUT/fig10b/e9b_damage.csv" "$OUT/fig10b/e9b_calibration.csv"
  keep fig10b data/fig10_bi_cost/e9b_damage.csv "$OUT/fig10b/e9b_damage.csv"
  keep fig10b data/shared_bi_package/e9b_damage.csv         "$OUT/fig10b/e9b_damage.csv"
  keep fig10b data/shared_bi_package/e9b_calibration.csv    "$OUT/fig10b/e9b_calibration.csv"
}

# --- Sec. V closed-loop completion times: 2 workloads x 3 snoop schemes, window traces.  ~10 s
# Closed loop = an operation is issued when the previous one has completed plus its trace gap (CXL_CLOSED_LOOP=1).
exp_bi_closed() {
  unpack e12_ycsb_a e12_kmeans
  ls "$SIM"/input/trace/e12_ycsb_a_host0.txt > /dev/null 2>&1 || { echo "bi_closed | input/trace/e12_* traces missing | FAIL" | tee -a "$OUT/summary.txt"; return 1; }
  [ -x "$DT_BIN" ] || { echo "design-test binary missing: $DT_BIN (run: python3 experiments/build.py)"; return 2; }
  local wl
  for wl in ycsb_a kmeans; do
    CXL_CLOSED_LOOP=1 E9D_PREFIX=e12_$wl E9D_CFG_INV=config_bi_e9d_inv.yaml E9D_CFG_DATA=config_bi_e9d_data.yaml dt_run bi_closed closed_${wl}_a --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' &
    CXL_CLOSED_LOOP=1 E9D_PREFIX=e12_$wl E9D_CFG_INV=config_bi_e9d_sel.yaml E9D_CFG_DATA=config_bi_e9d_sel.yaml dt_run bi_closed closed_${wl}_b --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' &
  done; wait
  python3 "$COMMON/tools/sec5_replay_csv.py" closed "$OUT/bi_closed" "$OUT/bi_closed/e12_closed_loop.csv"
  keep bi_closed data/shared_bi_package/e12_closed_loop.csv "$OUT/bi_closed/e12_closed_loop.csv"
}

# --- Sec. V host-count sweep: one 4-thread ycsb_a capture folded onto 2, 3 and 4 hosts, 3 snoop schemes.  ~3 min
exp_bi_hosts() {
  unpack n2_ycsb_a n4_ycsb_a e9d_ycsb_a
  ls "$SIM"/input/trace/n2_ycsb_a_host0.txt "$SIM"/input/trace/n4_ycsb_a_host3.txt > /dev/null 2>&1 || { echo "bi_hosts | input/trace/n{2,4}_ycsb_a_* traces missing | FAIL" | tee -a "$OUT/summary.txt"; return 1; }
  [ -x "$DT_BIN" ] || { echo "design-test binary missing: $DT_BIN (run: python3 experiments/build.py)"; return 2; }
  local n pre nh c
  for n in 2 3 4; do
    pre=n${n}_ycsb_a; nh=3; c=config_bi_e9d_
    [ $n = 3 ] && pre=e9d_ycsb_a; [ $n = 4 ] && { nh=4; c=config_bi_e9d_n4_; }
    E9D_PREFIX=$pre E9D_NHOSTS=$nh E9D_CFG_INV=${c}inv.yaml E9D_CFG_DATA=${c}data.yaml dt_run bi_hosts hosts_n${n}_a --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' &
    E9D_PREFIX=$pre E9D_NHOSTS=$nh E9D_CFG_INV=${c}sel.yaml E9D_CFG_DATA=${c}sel.yaml dt_run bi_hosts hosts_n${n}_b --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' &
  done; wait
  python3 "$COMMON/tools/sec5_replay_csv.py" hosts "$OUT/bi_hosts" "$OUT/bi_hosts/nsweep_summary.csv"
  keep bi_hosts data/shared_bi_package/nsweep_summary.csv "$OUT/bi_hosts/nsweep_summary.csv"
}

# --- Table VIII: snoop-filter capacity sweep, 2 workloads x 3 capacities x (BISnpInv, BISnpData).  ~2 min
exp_tab8() {
  unpack e9d_kmeans e9d_ycsb_c
  ls "$SIM"/input/trace/e9d_kmeans_host0.txt > /dev/null 2>&1 || { echo "tab8 | input/trace/e9d_* traces missing | FAIL" | tee -a "$OUT/summary.txt"; return 1; }
  [ -x "$DT_BIN" ] || { echo "design-test binary missing: $DT_BIN (run: python3 experiments/build.py)"; return 2; }
  local wl cap ci cd
  for wl in kmeans ycsb_c; do for cap in unlimited 131072 65536; do
    if [ $cap = unlimited ]; then ci=config_bi_e9d_inv.yaml; cd=config_bi_e9d_data.yaml; else ci=config_bi_e9d_sf${cap}_inv.yaml; cd=config_bi_e9d_sf${cap}_data.yaml; fi
    E9D_PREFIX=e9d_$wl E9D_CFG_INV=$ci E9D_CFG_DATA=$cd dt_run tab8 t8_${wl}_$cap --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' &
  done; done; wait
  python3 "$EXP_DIR/table8_snoop-filter/scripts/tab8_csv.py" "$OUT/tab8" "$ARTIFACT/data/shared_bi_package/e9d_summary.csv" "$OUT/tab8/e9d_summary.csv"
  keep tab8 data/shared_bi_package/e9d_summary.csv "$OUT/tab8/e9d_summary.csv"
}

# --- Fig 9 (c): wall time of the bank-level (V0) and the simple (V2a) DRAM model. CXL-B, 9 read ratios x 2 models,
# FIG9C_REPS repetitions each (default 10, as in the paper: 180 runs, 45 min), one at a time on core FIG9_CORE (default 2).
# Linux only (taskset, GNU time). The verdict checks the event counts and the speed-up (see fig9_ablation-scalability/scripts/fig9_timing_compare.py).
timing_only_linux() {
  [ "$(uname -s)" = Linux ] && command -v taskset > /dev/null && [ -x /usr/bin/time ] && return 0
  echo "$1 | wall-clock measurement: needs Linux with taskset and /usr/bin/time | FAIL" | tee -a "$OUT/summary.txt"; return 1
}
timing_keep() {   # timing_keep <experiment> <cost|scale> <path in artifact> <rerun file>
  local name=$1 mode=$2 dst=$3 src=$4 verdict
  [ -s "$src" ] || { echo "$name | $dst | FAIL (not produced: $src)" | tee -a "$OUT/summary.txt"; return 1; }
  mkdir -p "$(dirname "$OUT/data/$dst")"; cp "$src" "$OUT/data/$dst"
  verdict=$(python3 "$EXP_DIR/fig9_ablation-scalability/scripts/fig9_timing_compare.py" "$mode" "$ARTIFACT/$dst" "$src" 2>&1 | tail -1)
  echo "$name | $dst | $verdict" | tee -a "$OUT/summary.txt"; [[ $verdict == PASS* ]]
}
exp_fig9c() {
  timing_only_linux fig9c || return 1
  AE_BIN=$BIN bash "$EXP_DIR/fig9_ablation-scalability/inputs/fig9c_dram_model_cost/scripts/run_cost.sh" "$REPO" "$OUT/fig9c" "${FIG9_CORE:-2}" "${FIG9C_REPS:-10}" > "$OUT/fig9c/harness.log" 2>&1
  python3 "$EXP_DIR/fig9_ablation-scalability/inputs/fig9c_dram_model_cost/scripts/fix_bw_from_logs.py" "$OUT/fig9c/cost_10rep.csv" "$OUT/fig9c/logs" > /dev/null 2>&1
  timing_keep fig9c cost data/fig9c_dram_model_cost/cost_10rep.csv "$OUT/fig9c/cost_10rep.csv"
}

# --- Fig 9 (d),(e): simulation speed for 17 host/device/switch configurations, 4M requests each, FIG9DE_REPS repetitions
# (default 3, as in the paper: 51 runs, 2 h 10 min), and a cycles profile of five of them when `perf` may be used
# (FIG9DE_PROFILE=0 skips it; panel (e) then keeps the authors' profile). Linux only.
exp_fig9de() {
  timing_only_linux fig9de || return 1
  local prof=${FIG9DE_PROFILE:-1}; perf stat -e cycles true > /dev/null 2>&1 || prof=0
  AE_BIN=$BIN X2F_REPS=${FIG9DE_REPS:-3} X2F_PROFILE=$prof bash "$EXP_DIR/fig9_ablation-scalability/inputs/fig9de_scalability/scripts/run_scaling.sh" "$REPO" "$OUT/fig9de/runs" "${FIG9_CORE:-2}" > "$OUT/fig9de/harness.log" 2>&1
  mkdir -p "$OUT/fig9de/res"
  python3 "$EXP_DIR/fig9_ablation-scalability/inputs/fig9de_scalability/scripts/collect_scaling.py" "$OUT/fig9de/runs" "$OUT/fig9de/res" rerun "$(uname -n)" "${FIG9_CORE:-2}" > "$OUT/fig9de/collect.log" 2>&1
  local rc=0
  timing_keep fig9de scale data/fig9de_scalability/x2f_scale.csv "$OUT/fig9de/res/x2f_scale.csv" || rc=1
  [ -s "$OUT/fig9de/res/x2f_profile.csv" ] && cp "$OUT/fig9de/res/x2f_profile.csv" "$OUT/data/data/fig9de_scalability/x2f_profile.csv"
  return $rc
}

# --- Table VI: Milvus (HNSW, IVF-FLAT) and llama.cpp (OLMoE, Phi-3) traces, 8 hosts, two devices = 8 cells.
# 7 min to 3 h and 2 to 11 GB of memory per cell. APP_TRACE_ROOT = folder that holds batch_t8/ (application traces).
# TAB6_CELLS / TAB6_DEVICES / TAB6_PARALLEL select cells (see table6_applications/scripts/tab6_cells.sh). Each cell is compared with the
# authors' rows; data/.../app_r11.csv = the authors' file with the re-run cells replaced.
exp_tab6() {
  [ -d "${APP_TRACE_ROOT:-}/batch_t8" ] || { echo "tab6 | APP_TRACE_ROOT/batch_t8 not found (application traces) | FAIL" | tee -a "$OUT/summary.txt"; return 1; }
  BIN=$BIN bash "$EXP_DIR/table6_applications/scripts/tab6_cells.sh" "$EXP_DIR/table6_applications/inputs/tab6_applications" "$OUT/tab6/app" 2>&1 | tee "$OUT/tab6/harness.log"
  python3 "$EXP_DIR/table6_applications/inputs/tab6_applications/scripts/parse_app.py" "$OUT/tab6/app" "$OUT/tab6/app_r11.csv" > "$OUT/tab6/parse.log" 2>&1
  local merged="$OUT/data/data/tab6_applications/app_r11.csv" rc=0; mkdir -p "$(dirname "$merged")"
  python3 "$EXP_DIR/table6_applications/scripts/tab6_compare.py" "$ARTIFACT/data/tab6_applications/app_r11.csv" "$OUT/tab6/app_r11.csv" "$merged" > "$OUT/tab6/compare.txt" 2>&1 || rc=1
  [ -s "$OUT/tab6/compare.txt" ] || echo "no cell produced (see $OUT/tab6/harness.log) | FAIL" > "$OUT/tab6/compare.txt"
  sed 's/^/tab6 | /' "$OUT/tab6/compare.txt" | tee -a "$OUT/summary.txt"
  return $rc
}

exp_smoke() { exp_fig6kl; }   # shortest experiment that exercises build, trace generation, simulator, and comparison

ALL="fig5 fig6 fig6kl fig7 fig8 fig9ab fig10a fig10b tab4 tab5 tab8 bi_robust bi_closed bi_hosts"
[ $# -ge 1 ] || { sed -n '2,8p' "$0"; exit 1; }
[ "$1" = list ] && { echo "$ALL (smoke = fig6kl; required = all of them)"; exit 0; }
need_bin; mkdir -p "$OUT"; cd "$SIM"
names="$*"; [ "$1" = required ] && names=$ALL
rc=0
for n in $names; do
  declare -F "exp_$n" > /dev/null || { echo "unknown experiment: $n"; rc=1; continue; }
  d=$n; [ "$n" = smoke ] && d=fig6kl
  mkdir -p "$OUT/$d"; echo "=== $n ($(date '+%H:%M:%S'))"; SECONDS=0
  "exp_$n" || rc=1
  echo "    $n finished in ${SECONDS}s"
done
echo; echo "summary: $OUT/summary.txt"; exit $rc
