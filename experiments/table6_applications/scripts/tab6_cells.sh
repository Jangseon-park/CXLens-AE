#!/bin/bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# tab6_cells.sh <harness dir> <out dir>: run the application cells of Table VI.
#
# A cell is one workload on one device with eight hosts. BIN is the simulator binary; APP_TRACE_ROOT holds
# batch_t8/<workload>/<workload>_host{0..7}.txt[.gz|.zst]. Run from the simulator root.
#   TAB6_CELLS     workloads to run (default: all four)
#   TAB6_DEVICES   devices (default: cxla cxlb)
#   TAB6_PARALLEL  cells run at the same time (default 2)
# Memory and run time per cell on an AMD EPYC 9124: milvus_hnsw 2 GB, 7 min; milvus_ivf_flat 6 GB, 50 min;
# llama_decode_olmoe1b7b_c8 4 GB, 50 min; llama_decode_phi3_c8 11 GB, 3 h.
set -u
H=$1; OUT=$2; mkdir -p "$OUT"
CELLS=${TAB6_CELLS:-milvus_hnsw milvus_ivf_flat llama_decode_olmoe1b7b_c8 llama_decode_phi3_c8}
DEVICES=${TAB6_DEVICES:-cxla cxlb}
one() {   # one <device> <workload>
  local scale=""; case $2 in llama_decode_*) scale=0.40;; esac      # tick scale of the LLM traces
  echo "START $2 $1 $(date '+%H:%M:%S')"
  TICK_SCALE=$scale bash "$H/scripts/run_app.sh" "$1" "$2" 8 "$OUT" > "$OUT/cell_$1_$2.log" 2>&1
  echo "END   $2 $1 rc=$? $(date '+%H:%M:%S')"
}
export -f one; export H OUT
for wl in $CELLS; do for d in $DEVICES; do echo "$d $wl"; done; done | xargs -P "${TAB6_PARALLEL:-2}" -L 1 bash -c 'one "$@"' _
