#!/bin/zsh
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Figure 9 (a), (b): shared-queue ablation - read-ratio sweep of the 4-channel devices.
# Usage: AE_BIN=<simulator binary> ./run_all.sh <REPO> [OUT=rerun]
set -e
HERE=${0:A:h}; REPO=${1:?repo}; OUT=$HERE/${2:-rerun}; mkdir -p $OUT
if [[ "$3" == --build ]]; then (cd $REPO && mkdir -p build/stand-alone/build_cm && cd build/stand-alone/build_cm && cmake ../../.. -DCMAKE_BUILD_TYPE=Release > /dev/null && make -j8 CXL_Universal > /dev/null); fi
BIN=${AE_BIN:-$REPO/build/stand-alone/build_cm/CXL_Universal/bin/CXL_Universal}; [ -x $BIN ] || { echo "binary missing: $BIN (use --build)"; exit 1; }
for s in v1_disguise 'Raw e2e lat' 'PACK FINAL' PACK-TRACE; do grep -q -a "$s" $BIN || { echo "binary lacks '$s' — build from this commit"; exit 1; }; done
JOBS=${JOBS:-6} $HERE/scripts/ratio_sweep.sh $BIN $OUT 4ch
python3 $HERE/scripts/extract_summary.py $OUT
