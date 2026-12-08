#!/bin/bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# run_one.sh <run_name> <config_yaml_basename> <workload>
# Runs E9d_ReplaySmoke in single-config mode from an isolated working dir
# (dump files per run), log -> results/<run_name>.log
set -uo pipefail
RUN=$1; CFG=$2; WL=$3
ROOT=${BIR_ROOT:-$(cd "$(dirname "$0")/../../.." && pwd)}
BUILD=${BIR_BUILD:-$ROOT/design-test/build_bir}
OUT=${BIR_OUT:-$ROOT/harness/tab7_bi_robustness/results}
mkdir -p "$BUILD/runs/$RUN" "$OUT"
cd "$BUILD/runs/$RUN" || exit 1
if [ -n "${BIR_SLIM:-}" ]; then
  # BIR_SLIM=1: drop the per-message [BI-TRACE] lines (99.9% of the log, not read by collect.py)
  # and the per-run dump dir; a full set of 48 runs otherwise takes ~6.5 GB.
  E9D_PREFIX=e9d_$WL E9D_CFG_INV=$CFG E9D_CFG_DATA=$CFG \
    ../../CXL_Universal_DesignTest --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' 2>&1 \
    | grep -a -v '\[BI-TRACE\]' > "$OUT/$RUN.log"
  rc=${PIPESTATUS[0]}
  cd "$BUILD" && rm -rf "$BUILD/runs/$RUN"
else
  E9D_PREFIX=e9d_$WL E9D_CFG_INV=$CFG E9D_CFG_DATA=$CFG \
    ../../CXL_Universal_DesignTest --gtest_filter='DT_BI_E9_Experiment.E9d_ReplaySmoke' \
    > "$OUT/$RUN.log" 2>&1
  rc=$?
fi
echo "$RUN rc=$rc $(grep -o 'wall=[0-9.]*s' "$OUT/$RUN.log" | head -1)"
exit $rc
