#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""sec5_replay_csv.py closed LOG_DIR OUT_CSV | hosts LOG_DIR OUT_CSV: Sec. V tables from E9d_ReplaySmoke logs.

closed: logs closed_<workload>_<run>.log (CXL_CLOSED_LOOP=1) -> workload, scheme, completion time of host 0 (ms), % vs. inv.
hosts : logs hosts_n<N>_<run>.log -> the format of nsweep_summary.csv (snoops, owner fetches and latencies per host count)."""
import csv, glob, os, re, sys
mode, logdir, out = sys.argv[1:4]
SCH = {"inv": "inv", "data": "data", "sel": "sel"}
def runs(path):
    """{scheme: (bi_req, h0_sent, read_lat, write_lat, makespan_ms)} for every config replayed in one log."""
    t = re.sub(r"\x1b\[[0-9;]*m", "", open(path, errors="ignore").read()); res = {}
    for m in re.finditer(r"\[E9d config_bi_e9d_(?:n\d+_)?(inv|data|sel)\.yaml\] wall=[\d.]+s bi_req=(\d+).*?h0 sent=(\d+) recv=\d+ read_lat=(\d+)ns write_lat=(\d+)ns.*?makespan=([\d.]+)ms", t, re.S):
        res.setdefault(m.group(1), (int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)), float(m.group(6))))
    return res
pct = lambda a, b: "0" if a == b and False else f"{(a / b - 1) * 100:+.1f}"
rows = []
if mode == "closed":
    for wl in ("ycsb_a", "kmeans"):
        d = {}
        for p in sorted(glob.glob(os.path.join(logdir, f"closed_{wl}_*.log"))): d.update(runs(p))
        for s in ("inv", "data", "sel"):
            rows.append([wl, s, f"{d[s][4]:.3f}", "0" if s == "inv" else f"{(d[s][4] / d['inv'][4] - 1) * 100:+.2f}"])
    hdr = ["workload", "scheme", "h0_completion_ms", "vs_inv_pct"]
else:
    for n, thr in ((2, 2), (3, 2), (4, 1)):
        d = {}
        for p in sorted(glob.glob(os.path.join(logdir, f"hosts_n{n}_*.log"))): d.update(runs(p))
        for s in ("inv", "data", "sel"):
            sn, sent, rl, wl_, _ = d[s]
            rows.append([n, s, sn, "0" if s == "inv" else pct(sn, d["inv"][0]), sent, rl, wl_, "0" if s == "inv" else pct(wl_, d["inv"][3]), thr])
    hdr = ["N", "scheme", "total_snoops", "snoop_vs_inv_pct", "h0_fetch", "h0_read_ns", "h0_write_ns", "write_vs_inv_pct", "h0_threads"]
with open(out, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(hdr); w.writerows(rows)
print(f"wrote {out} ({len(rows)} rows)")
