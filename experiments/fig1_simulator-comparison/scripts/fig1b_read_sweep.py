#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""fig1b_read_sweep.py BIN CONFIG OUT_CSV [bw,bw,...]: CXLens standalone read sweep of the simulator comparison (Fig. 1 b).

30,000 random 64 B reads at a fixed interval per offered bandwidth (GiB/s). Reports achieved bandwidth, latency and the wall
time of the whole simulator process (start-up included, as for the other simulators)."""
import os, random, re, subprocess, sys, tempfile, time, csv
BIN, CFG, OUT = sys.argv[1:4]; GRID = [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [1, 4, 8, 16, 24, 32]
GIB = 1 << 30; rows = []
for bw in GRID:
    ival = max(2, int(round(64 / (bw * GIB) * 1e12))); n = 30000
    rng = random.Random(0xC0FFEE); buf = 256 * 1024 * 1024; mask = ~63 & 0xFFFFFFFFFFFFFFFF
    d = tempfile.mkdtemp(prefix="cxlens_sa_")
    with open(f"{d}/trace.trace", "w") as f:
        f.write("# cmd addr size tick\n"); tick = 2
        for i in range(n):
            f.write(f"0 0x{rng.randrange(buf) & mask:016x} 64 {tick}\n"); tick += ival
    t0 = time.perf_counter()
    p = subprocess.run([BIN, "-c", os.path.abspath(CFG), "-t", f"{d}/trace.trace", "-r", "result.txt"], capture_output=True, text=True, timeout=600, cwd=d)
    wall = time.perf_counter() - t0; log = p.stdout + p.stderr
    m = re.search(r"Read\s+-\s+Average bandwidth:\s*([\d.]+)GiB/s.*?Average latency:\s*([\d.]+)ns", log)
    rows.append([f"{bw:g}", ival, m.group(1) if m else "", m.group(2) if m else "", n, f"{wall:.2f}", f"{wall / n * 1000:.4f}"])
    print(f"standalone@{bw:g}: bw={rows[-1][2]} GiB/s lat={rows[-1][3]} ns wall={wall:.2f} s")
with open(OUT, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["offered_bw", "period_ticks", "achieved_bw_gib", "read_lat_ns", "total_reads", "wall_time_s", "sec_per_1k_req"]); w.writerows(rows)
