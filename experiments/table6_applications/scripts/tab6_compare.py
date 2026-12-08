#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""tab6_compare.py REF.csv NEW.csv MERGED.csv: compare re-run application cells (Table VI) with the authors' rows.

A cell = (workload, device, hosts, tick scale); its host rows must equal the authors' rows in every column except
wall_s and peak_mib. Prints one verdict line per re-run cell ("<workload> <device> | PASS ..."), writes MERGED.csv
= the authors' file with the rows of the re-run cells replaced, and exits 1 when a cell differs."""
import csv
import sys

ref_path, new_path, merged_path = sys.argv[1:4]
with open(ref_path, newline="") as f:
    rd = csv.DictReader(f); cols = rd.fieldnames; ref = list(rd)
with open(new_path, newline="") as f:
    new = list(csv.DictReader(f))
key = lambda r: (r["workload"], r["device"], r["threads"], r["trace_tick_scale"], r["host_id"])
check = [c for c in cols if c not in ("wall_s", "peak_mib")]
new_by = {key(r): r for r in new}; ref_by = {key(r): r for r in ref}
cells = sorted({key(r)[:4] for r in new})
bad = 0
for cell in cells:
    rows = [k for k in new_by if k[:4] == cell]
    want = [k for k in ref_by if k[:4] == cell]
    same = sum(1 for k in rows if k in ref_by and all(new_by[k].get(c) == ref_by[k].get(c) for c in check))
    tp = "qps" if new_by[rows[0]].get("qps") not in (None, "", "nan") else "tokens_per_s"
    ok = bool(want) and len(rows) == len(want) == same
    bad += not ok
    print(f"{cell[0]} {cell[1]} | " + (f"PASS ({same} host rows identical; {tp} {float(new_by[rows[0]][tp]):.1f})" if ok else
                                       f"FAIL ({same} of {len(want)} host rows identical)" if want else "FAIL (cell not in the authors' data)"))
with open(merged_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n"); w.writeheader()
    for r in ref:
        w.writerow({c: new_by.get(key(r), r).get(c, "") for c in cols})
sys.exit(1 if bad or not cells else 0)
