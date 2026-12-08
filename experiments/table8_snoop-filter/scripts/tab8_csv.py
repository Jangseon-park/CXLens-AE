#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""tab8_csv.py LOG_DIR SHIPPED_CSV OUT_CSV: Table VIII data from the E9d_ReplaySmoke logs.

LOG_DIR holds t8_<workload>_<capacity>.log (capacity: unlimited, 131072, 65536). The rows of these runs replace
the matching rows of the shipped e9d_summary.csv; all other rows (not used by a paper item) are kept."""
import csv, glob, os, re, sys
logdir, shipped, out = sys.argv[1:4]
new = {}
for p in sorted(glob.glob(os.path.join(logdir, "t8_*.log"))):
    wl, cap = re.match(r"t8_(.+)_(unlimited|\d+)\.log", os.path.basename(p)).groups()
    t = re.sub(r"\x1b\[[0-9;]*m", "", open(p, errors="ignore").read())
    cfg = re.findall(r"\[E9d (config\S+)\] wall=[\d.]+s bi_req=(\d+)", t)
    h0 = re.findall(r"h0 sent=(\d+) recv=\d+ read_lat=(\d+)ns write_lat=(\d+)ns", t)
    ev = re.findall(r"evict_bisnp=(\d+)", t)
    assert len(cfg) == len(h0) == len(ev) == 2, f"{p}: expected two runs (inv, data)"
    for (c, snoops), (sent, rl, wlat), e in zip(cfg, h0, ev):
        new[(wl, cap, "inv" if "_inv" in c else "data")] = [snoops, sent, rl, wlat, e]
rows = list(csv.DictReader(open(shipped))); n = 0
with open(out, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(rows[0].keys())
    for r in rows:
        k = (r["workload"], r["sf_capacity_lines"], r["scheme"])
        if k in new:
            r["total_snoops"], r["h0_device_sent"], r["h0_read_lat_ns"], r["h0_write_lat_ns"], r["evict_bisnp"] = new[k]; n += 1
        w.writerow(r.values())
print(f"wrote {out} ({n} of {len(rows)} rows from {len(new) // 2} runs)")
