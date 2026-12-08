#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Build the TOR-removed reference: copy the single-host reference files and subtract TOR_NS from every real latency column
(zero latencies and all bandwidth columns untouched). usage: make_tor_ref.py [SRC_DIR=../fig8_switch_single_host/ref] [DST_DIR=../ref] [TOR_NS=400]"""
import csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "..", "fig8_switch", "inputs", "fig8_switch_single_host", "ref")
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "ref")
TOR = float(sys.argv[3]) if len(sys.argv) > 3 else 400.0
FILES = {"cpu_h_thread_sweep_ref.csv": ["latency_ns", "read_lat", "write_lat"], "cpu_i_thread_sweep_ref.csv": ["latency_ns", "read_lat", "write_lat"],
         "read_ratio_ref.csv": ["probe_lat_ns"], "contention_ref.csv": ["p0_lat_ns", "p1_lat_ns"]}
os.makedirs(DST, exist_ok=True)
for f, cols in FILES.items():
    rows = list(csv.DictReader(open(os.path.join(SRC, f)))); hdr = list(rows[0].keys())
    for r in rows:
        for c in cols:
            v = r.get(c, "")
            try: x = float(v)
            except (TypeError, ValueError): continue
            if x > 0: r[c] = f"{x - TOR:.1f}"
    with open(os.path.join(DST, f), "w", newline="") as o:
        w = csv.DictWriter(o, fieldnames=hdr); w.writeheader(); w.writerows(rows)
    print(f"{f}: {len(rows)} rows, {cols} -{TOR:.0f} ns")
