#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""fig10b_csv.py E9B_LOG OUT_DAMAGE_CSV OUT_CALIBRATION_CSV: Fig 10 (b) data from the E9b_RefetchFeedback log.

Writes the two tables of the log in the format of the shipped e9b_damage.csv (operating points knee_S<S*> and
saturation_S3000, four round periods each) and e9b_calibration.csv (bystander spacing sweep)."""
import csv, re, sys
log, out_damage, out_cal = sys.argv[1:4]
t = re.sub(r"\x1b\[[0-9;]*m", "", open(log, errors="ignore").read())
cal = re.findall(r"S=\s*(\d+) \| bystander ([\d.]+) GB/s\s+(\d+)ns", t)
with open(out_cal, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["bystander_spacing_ticks", "bystander_bw_GBps", "bystander_lat_ns"]); w.writerows(cal)
row = re.compile(r"^\S.*?:\s+(\d+) \|\s+([\d.]+) GB/s \|\s+([\d.]+) GB/s\s+(\d+)ns \(\s*(\d+)ns rf=(\d+)\s*\) \|\s+([\d.]+) GB/s\s+(\d+)ns \(\s*(\d+)ns rf=(\d+)\)", re.M)
blocks = re.split(r"==== E9b: bystander damage vs coherence intensity \(S=(\d+)( = S\*)?", t)
n = 0
with open(out_damage, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["operating_point", "P_us", "refetch_load_GBps", "inv_by_bw_GBps", "inv_by_lat_ns", "inv_h0_lat_ns", "inv_refetch",
                "down_by_bw_GBps", "down_by_lat_ns", "down_h0_lat_ns", "down_refetch"])
    for i in range(1, len(blocks), 3):
        op = ("knee_S" if blocks[i + 1] else "saturation_S") + blocks[i]
        for m in row.finditer(blocks[i + 2]):
            w.writerow([op] + list(m.groups())); n += 1
assert n == 8 and len({b for b in blocks[1::3]}) == 2, "expected two operating points with four round periods each"
print(f"wrote {out_damage} ({n} rows), {out_cal} ({len(cal)} rows)")
