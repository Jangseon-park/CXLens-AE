#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""tab7_csv.py BI_ROBUST_CSV SHIPPED_CSV OUT_CSV: Table VII data from the baseline runs of the robustness sweep.

The twelve rows with param == none (4 workloads x inv / data / selective) are written in the format and row
order of the shipped e10_summary.csv."""
import csv, sys
robust, shipped, out = sys.argv[1:4]
src = {(r["workload"], r["scheme"]): r for r in csv.DictReader(open(robust)) if r["param"] == "none"}
rows = list(csv.DictReader(open(shipped)))
with open(out, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(rows[0].keys())
    for r in rows:
        s = src[(r["workload"], r["scheme"])]; sel = r["scheme"] == "selective"
        w.writerow([r["workload"], r["scheme"], s["snoops"], s["fetches"], s["h0_read_lat_ns"], s["h0_write_lat_ns"],
                    s["sel_data"] if sel else "", s["sel_inv"] if sel else ""])
print(f"wrote {out} ({len(rows)} rows)")
