#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""stats_collection=false leaves the BW meter at 0: recompute bw_gibs = requests x 64 B / Total Ticks (ps) from each run's log,
and add total_ticks_ps, sent, recv (conservation).  usage: fix_bw_from_logs.py <cost_10rep.csv> <logs_dir> [out.csv]"""
import csv, os, re, sys
src, logs = sys.argv[1], sys.argv[2]; out = sys.argv[3] if len(sys.argv) > 3 else src
rows = list(csv.DictReader(open(src))); cols = list(rows[0].keys())
for c in ("total_ticks_ps", "sent", "recv", "msg_conserved"):
    if c not in cols: cols.append(c)
for r in rows:
    base = os.path.join(logs, f"{r['variant']}_{r['device']}_r{r['read_ratio']}_rep{r['rep']}.log")
    t = "".join(open(base + ext, errors="ignore").read() for ext in ("", ".time") if os.path.exists(base + ext))
    m = re.search(r"Total Instructions: (\d+), Total Ticks: (\d+)", t); s = re.search(r"HostTraceDownwardModule: sent=(\d+) pending_read=(\d+) pending_write=(\d+)", t); rc = re.search(r"Recv count: read=(\d+) write=(\d+) total=(\d+)", t)
    if m:
        n, ticks = int(m.group(1)), int(m.group(2)); r["total_ticks_ps"] = ticks; r["bw_gibs"] = f"{n * 64 / (ticks * 1e-12) / 2**30:.2f}"
    r["sent"] = s.group(1) if s else ""; r["recv"] = rc.group(3) if rc else ""
    r["msg_conserved"] = int(bool(s and rc and s.group(1) == rc.group(3) == r["requests"] and s.group(2) == s.group(3) == "0"))
with open(out, "w", newline="") as f: w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
print(len(rows), "rows; conserved:", sum(r["msg_conserved"] for r in rows), "bw from ticks:", sum(1 for r in rows if r.get("total_ticks_ps")))
