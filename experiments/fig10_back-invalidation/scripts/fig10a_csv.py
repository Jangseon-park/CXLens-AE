#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""fig10a_csv.py E8_LOG SHIPPED_CSV OUT_CSV: Fig 10 (a) data from the DT_BI_E8_Experiment log.

Reads the "E8a benefit vs load" table of the log and writes it in the format of the shipped
e8a_benefit_vs_load.csv (the offered-load column is copied from the shipped file by spacing)."""
import csv, re, sys
log, shipped, out = sys.argv[1:4]
t = re.sub(r"\x1b\[[0-9;]*m", "", open(log, errors="ignore").read())
t = t[t.index("==== E8a benefit vs load"):]
row = re.compile(r"^\S.*?:\s+(\d+) \|\s+([\d.]+) GB/s\s+(\d+)ns \|\s+([\d.]+)ns \(n=\d+ rf=(\d+)\) \|\s+([\d.]+)ns \(n=\d+ rf=(\d+)\) \|\s+([\d.]+) ns", re.M)
got = {m.group(1): m.groups()[1:] for m in row.finditer(t)}
ref = list(csv.DictReader(open(shipped)))
with open(out, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(ref[0].keys())
    for r in ref:
        bw, lat, inv, inv_rf, dn, dn_rf, ben = got[r["spacing_ticks"]]
        w.writerow([r["spacing_ticks"], r["offered_bg_GBps"], bw, lat, inv, inv_rf, dn, dn_rf, ben])
print(f"wrote {out} ({len(ref)} rows)")
