#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""tab7_perf_projection.py E10_SUMMARY_CSV OUT_CSV: blocking-core execution-time projection of Sec. V.

exec = compute time (scheme-invariant) + sum of miss stalls. Model R (k-means) counts read stalls only, model RW
(YCSB) read and write stalls. Miss counts and compute time come from the replayed traces (constants below);
the per-miss latencies are the owner host's average read / write latency in e10_summary.csv."""
import csv, sys
src, out = sys.argv[1:3]
lat = {(r["workload"], {"selective": "sel"}.get(r["scheme"], r["scheme"])): (int(r["h0_read_lat_ns"]), int(r["h0_write_lat_ns"]))
       for r in csv.DictReader(open(src))}
counts = {"kmeans": (549931, 275707, 240.1), "ycsb_c": (866401, 235716, 52.9),          # reads, writes, compute ms
          "ycsb_b": (1021866, 318147, 53.0), "ycsb_a": (1261331, 571336, 54.9)}
use_write = {"kmeans": False, "ycsb_c": True, "ycsb_b": True, "ycsb_a": True}
with open(out, "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["workload", "model", "scheme", "exec_ms", "vs_inv_pct"])
    for wl, (nr, nw, comp) in counts.items():
        base = None
        for sch in ("inv", "data", "sel"):
            r, wr = lat[(wl, sch)]
            e = comp + (nr * r + (nw * wr if use_write[wl] else 0)) / 1e6
            base = base or e
            w.writerow([wl, "RW" if use_write[wl] else "R", sch, f"{e:.0f}", f"{100 * (e / base - 1):+.1f}"])
print(f"wrote {out}")
