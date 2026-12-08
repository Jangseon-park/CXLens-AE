#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Fig 8 read-ratio panel: collect the nine W-shape runs of the switch experiment into one CSV.

  python3 fig8_read_ratio.py <OUT>/cxlsw/wshape > read_ratio_sim.csv

Per run (<dir>/cpu_h_ws_<r>/run.log): total bandwidth = host "Average bandwidth" / 1.0737
(the meter reports decimal GB/s, the paper uses GiB/s), read latency = "Read - Raw e2e lat" avg.
"""
import re, sys
from pathlib import Path

U = 1.0737
print("read_ratio,total_bw_gib,read_lat_ns")
for r in ("0.1", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8", "0.9"):
    t = re.sub(r"\x1b\[[0-9;]*m", "", (Path(sys.argv[1]) / f"cpu_h_ws_{r}" / "run.log").read_text(errors="ignore"))
    bw = float(re.search(r"HostTraceUpwardCtrl:: Average bandwidth: ([\d.]+)GiB/s", t).group(1)) / U
    lat = float(re.search(r"Read  - Raw e2e lat \(ns[^)]*\): avg=([\d.]+)", t).group(1))
    print(f"{r},{round(bw, 3)},{round(lat, 3)}")
