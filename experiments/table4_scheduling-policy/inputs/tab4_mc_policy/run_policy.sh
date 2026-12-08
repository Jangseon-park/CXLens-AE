#!/bin/bash
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# run_policy.sh <BIN> <OUT_DIR>: Table IV sweep - 2 devices x 3 policies x 3 traffic modes, with the device configurations
# in cfg/ and the saturation traces in traces/ (same folder as this script).
BIN=$1; OUT=$2; H=$(cd "$(dirname "$0")" && pwd); mkdir -p "$OUT"; CSV=$OUT/cxl_policy_sweep.csv
echo "device,policy,mode,bw,lat,recv,avg_req,avg_rwd,avg_slots,s2m_fill_pct,s2m_busy_pct,s2m_slot_util_pct" > "$CSV"
for DEVICE in cxl_b cxl_a; do for POLICY in fr_fcfs_time watermark count_based; do
  sed "s/write_schedule_policy: \"[^\"]*\"/write_schedule_policy: \"${POLICY}\"/" "$H/cfg/config_${DEVICE}_master.yaml" > "$OUT/cfg_${DEVICE}_${POLICY}.yaml"
  for MODE in read write mixed; do
    W=$OUT/run_${DEVICE}_${POLICY}_${MODE}; mkdir -p "$W"
    O=$(cd "$W" && "$BIN" -c "$OUT/cfg_${DEVICE}_${POLICY}.yaml" -t "$H/traces/${DEVICE}_${MODE}.trace" -r out.txt 2>&1)
    LINE=$(echo "$O" | grep -a "Average bandwidth:" | head -1); BW=$(echo "$LINE" | sed 's/.*bandwidth: //;s/GiB.*//'); LAT=$(echo "$LINE" | sed 's/.*latency: //;s/ns.*//')
    RV=$(echo "$O" | grep -a "Recv count:" | head -1 | sed 's/.*total=//;s/ .*//'); M2S=$(echo "$O" | grep -a "M2S-PACK FINAL" | head -1)
    # Device-to-host flits: slots filled per sent flit, flit times that carried a flit, and their product (Table IV "Slot util.")
    S2M=$(echo "$O" | grep -a "S2M-PACK FINAL" | head -1); s2m() { echo "$S2M" | sed "s/.* $1=//;s/%.*//"; }
    echo "$DEVICE,$POLICY,$MODE,$BW,$LAT,$RV,$(echo "$M2S" | sed 's/.*avg_REQ=//;s/ .*//'),$(echo "$M2S" | sed 's/.*avg_RWD=//;s/ .*//'),$(echo "$M2S" | sed 's/.*avg_slots=//;s/\/15.*//'),$(s2m fill),$(s2m busy),$(s2m slot_util)" >> "$CSV"
  done; done; done
echo "saved $CSV ($(($(wc -l < "$CSV") - 1)) rows)"
