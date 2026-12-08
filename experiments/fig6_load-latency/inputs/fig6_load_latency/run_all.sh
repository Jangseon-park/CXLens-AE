#!/bin/zsh
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Figure 6 (a)-(j): thread sweep of CXL-B and CXL-A with the thread-equivalent load model.
# Usage: ./run_all.sh <BIN> [OUT_DIR=rerun] [cxl_b|cxl_a|both=both]
set -e
HERE=${0:A:h}; BIN=$1; OUT=$HERE/${2:-rerun}; WHICH=${3:-both}
[ -n "$BIN" ] && [ -x "$BIN" ] || { echo "usage: $0 <BIN> [OUT_DIR] [cxl_b|cxl_a|both]"; exit 1; }
for s in host_mlp_writes 'Raw e2e lat' write_latency_offset_cap_ns SysLatMgr; do
  grep -q -a "$s" $BIN || { echo "binary lacks '$s' (build from this commit): $BIN"; exit 1; }
done
for e in ${(k)parameters[(I)CXL_*]}; do unset $e; done
TL=$(python3 -c "print(','.join(map(str,range(1,21))))")
if [[ $WHICH != cxl_a ]]; then
  # CXL-B: read in-flight = min(40*(t-1), 800), write = min(150*(t-1), 290)
  python3 $HERE/scripts/thread_sweep.py cxl_b $HERE/configs/cfg_cxlb_V0.yaml $OUT \
    --k 40 --nmax 800 --kw 150 --nwmax 290 --threads $TL --jobs 6 --bin $BIN
fi
if [[ $WHICH != cxl_b ]]; then
  # CXL-A: read in-flight = min(40*(t-1), 800), write = min(120*(t-1), 265)
  python3 $HERE/scripts/thread_sweep.py cxl_a $HERE/configs/cfg_cxla_V0.yaml $OUT \
    --k 40 --nmax 800 --kw 120 --nwmax 265 --threads $TL --jobs 6 --bin $BIN
fi
