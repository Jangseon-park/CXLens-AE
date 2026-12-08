#!/bin/zsh
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Figure 8: CXL switch experiment - one host through the switch (thread sweep, read-ratio sweep) and two hosts
# contending through it. The measured latencies in ref/*.csv exclude the top-of-rack switch of the testbed (400 ns round
# trip); the host windows are derived from that reference.
# usage: AE_BIN=<simulator binary> ./run_all.sh <REPO> [OUT_DIR=rerun]
set -e
REPO=${1:A}; OUT=${2:-rerun}; HERE=${0:A:h}; FWD=${FWD:-110}   # 110 = refit to the TOR-removed reference (idle 594 vs 588, default); FWD=145 = literal 345-200 variant
BIN=${AE_BIN:-$REPO/build/stand-alone/build_switch/CXL_Universal/bin/CXL_Universal}
if [ ! -x "$BIN" ] || [[ " $* " == *" --build "* ]]; then cmake -S $REPO/build/stand-alone -B $REPO/build/stand-alone/build_switch -DCMAKE_BUILD_TYPE=Release && make -C $REPO/build/stand-alone/build_switch -j8; fi
S=$HERE/scripts; mkdir -p $OUT/cxlsw $OUT/contention_w08
echo "== reference: single-host latencies -400 ns (regenerated into $OUT/ref and checked against $HERE/ref)"
python3 $S/make_tor_ref.py $REPO/../fig8_switch/inputs/fig8_switch_single_host/ref $OUT/ref 400 > /dev/null && for f in $HERE/ref/*.csv; do cmp -s $f $OUT/ref/${f:t} || { echo "ref mismatch: ${f:t}"; exit 3; }; done
echo "== single host via switch: thread sweep (5 modes x {1,10,20,30,40}), windows refit to TOR-removed reference"
python3 $S/thread_sweep.py cpu_h $HERE/configs/cfg_sw_fwd$FWD.yaml $OUT/cxlsw --k 23 --n0 250 --nmax 1141 --kw 160 --nw0 215 --nwmax 435 --pattern random --threads 1,10,20,30,40 --bin $BIN
echo "== read-ratio sweep r = 0.1..0.9 (per-ratio in-flight from the adjusted reference)"
python3 $S/wshape_ratio_windows.py cpu_h $HERE/configs/cfg_sw_fwd$FWD.yaml $OUT/cxlsw --pattern random --bin $BIN
sed 's/\x1b\[[0-9;]*m//g' $OUT/cxlsw/cpu_h/runs/read/t01/run.log | awk '/=== Time Breakdown — Read/{p=1} p{print} /Total:/{if(p){p=0}}' > $OUT/cxlsw/breakdown_idle_read.txt
echo "== 2-host contention: p1 = 1,10,20,30,40, window scale 0.8"
python3 $S/contention_sweep.py $HERE/configs/cfg_2host_fwd${FWD}_tpl.yaml $OUT/contention_w08 --windows-from-ref --wratio 0.5 --k 23 --patterns load,mixed --pattern random --window-scale 0.8 --threads 1,10,20,30,40 --jobs 8 --bin $BIN | tee $OUT/contention_w08/sweep.log
grep -q "CONSERVATION FAIL" $OUT/contention_w08/sweep.log && { echo "ERROR: message conservation failed"; exit 4; }
echo "sweeps done"
