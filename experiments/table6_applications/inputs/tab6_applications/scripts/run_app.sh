#!/bin/bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# One application cell = (device, workload, N hosts). Run from the simulator root with BIN set to the simulator binary.
# usage: run_app.sh DEV(cxlb|cxla) WORKLOAD N OUTROOT
set -e
DEV=$1; WL=$2; N=$3; OUTROOT=$4; [ -n "$OUTROOT" ] || { echo "usage: run_app.sh DEV WORKLOAD N OUTROOT"; exit 1; }
ROOT=$(pwd); HERE=$(cd "$(dirname "$0")/.." && pwd); BIN=${BIN:-$ROOT/build/stand-alone/build/CXL_Universal/bin/CXL_Universal}
grep -qa "cache_write_policy" $BIN || { echo "FATAL: simulator binary lacks the host cache model"; exit 1; }
grep -qa "write_latency_offset_cap_ns" $BIN || { echo "FATAL: simulator binary lacks write_latency_offset_cap_ns"; exit 1; }
BASE=$HERE/configs/cfg_app_${DEV}.yaml; [ -s "$BASE" ] || { echo "FATAL: no config $BASE"; exit 1; }
TAG=app_${DEV}_${WL}_t${N}${TICK_SCALE:+_ts${TICK_SCALE}}
TRDIR=${APP_TRACE_ROOT:?set APP_TRACE_ROOT to the folder that holds batch_t8/}/batch_t${N}/${WL}; TRACES=""
for i in $(seq 0 $((N-1))); do F=""
  for CAND in $TRDIR/${WL}_host${i}.txt.zst $TRDIR/${WL}_host${i}.txt.gz $TRDIR/${WL}_host${i}.txt $TRDIR/sim/${WL}_host${i}.txt.zst $TRDIR/sim/${WL}_host${i}.txt.gz $TRDIR/sim/${WL}_host${i}.txt; do [ -f "$CAND" ] && F=$CAND && break; done
  [ -n "$F" ] || { echo "FATAL: missing trace host${i} under $TRDIR"; exit 1; }; TRACES="$TRACES $F"; done
OUT=$OUTROOT/${TAG}; mkdir -p $OUT; CFG=$OUT/config.yaml      # the configuration is written next to the results
GEN=$HERE/scripts/gen_bard_nhost.py; [ -f "$GEN" ] || GEN=$ROOT/analysis/validation/gen_bard_nhost.py
if [ "$N" = "1" ]; then cp $BASE $CFG; else python3 $GEN $BASE $CFG --hosts $N; fi
# LLM decode: the host's compute-only cycles per instruction are set with sim_knobs.trace_tick_scale = cpi / 0.5
if [ -n "$TICK_SCALE" ]; then grep -qa "trace_tick_scale" $BIN || { echo "FATAL: simulator binary lacks trace_tick_scale"; exit 1; }
  python3 - "$CFG" "$TICK_SCALE" <<'EOF'
import sys
p, scale = sys.argv[1:3]; s = open(p).read()
open(p, "w").write(s.replace("\nsim_knobs:\n", f"\nsim_knobs:\n  trace_tick_scale: {scale}   # LLM cpi calibration (APP): cpi = 0.5 ns x scale\n", 1))
EOF
  grep -q "trace_tick_scale: ${TICK_SCALE}" $CFG || { echo "FATAL: tick scale not applied"; exit 1; }; fi
cp $TRDIR/${WL}_report.txt $OUT/ 2>/dev/null || true
T0=$(date +%s.%N)
( cd $OUT && $BIN --config $CFG --trace $TRACES --result $OUT/bw.txt > $OUT/run.log 2>&1 ) || echo "FAIL $TAG"
T1=$(date +%s.%N); awk -v a="$T0" -v b="$T1" 'BEGIN{printf "wall_s=%.1f\n", b-a}' > $OUT/wall.txt
grep -q "Average bandwidth" $OUT/bw.txt $OUT/run.log 2>/dev/null || { echo "NO-BW $TAG"; exit 1; }
grep -qa "line_size_bytes: 64" $OUT/bw.txt $OUT/run.log 2>/dev/null || echo "WARN: cache init line missing"
PEAK=$( { cat /sys/fs/cgroup/memory.peak 2>/dev/null || cat /sys/fs/cgroup/memory/memory.max_usage_in_bytes 2>/dev/null; } | head -1 )
[ -n "$PEAK" ] && echo "MEMPEAK $TAG peak_mib=$((PEAK/1048576))" | tee $OUT/mempeak.txt
echo "CELL $TAG done $(cat $OUT/wall.txt) $(grep -o 'MMU warm-up completed: [0-9]* addresses' $OUT/bw.txt $OUT/run.log | head -1)"
