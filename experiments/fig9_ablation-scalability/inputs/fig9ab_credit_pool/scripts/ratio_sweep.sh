#!/bin/zsh
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Read-ratio sweep (mixed read/write traces, offered 100 GiB/s, thread-equivalent host windows), r = 0.1..0.9.
# Usage: ratio_sweep.sh <BIN> <OUT> [1ch|4ch|both=both]  -> OUT/ratio/<cfg name>/r<r>/run.log
HERE=${0:A:h}; BIN=${1:A}; OUT=${2:A}; WHICH=${3:-both}
TR=$HERE/../../../../common/shared_mixed_traces/traces
[ -d $TR/mixedseq_r0.5 ] || { mkdir -p $TR && tar xzf $TR/../traces_mixedseq.tar.gz -C $TR; }
for e in ${(k)parameters[(I)CXL_*]}; do unset $e; done
JOBS=${JOBS:-8}
for cfg in $HERE/../configs/cfg_{cxlb,cxla}_{V0,merged}_{on,off}{,_4ch}.yaml; do
  n=${${cfg:t}#cfg_}; n=${n%.yaml}
  [[ $WHICH == 1ch && $n == *_4ch ]] && continue; [[ $WHICH == 4ch && $n != *_4ch ]] && continue
  for r in 0.1 0.2 0.3 0.4 0.5 0.6 0.7 0.8 0.9; do
    D=$OUT/ratio/$n/r$r; mkdir -p $D
    ( cd $D && $BIN --config $cfg --trace $TR/mixedseq_r$r/mixed_rw_split_${r}_bw100GiB.txt --result bw.txt > run.log 2>&1 ) &
    while [ $(jobs -r | wc -l) -ge $JOBS ]; do sleep 0.5; done
  done
done; wait; echo "ratio sweep done: $OUT/ratio"
