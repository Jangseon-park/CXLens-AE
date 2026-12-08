#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Repeat a read-ratio trace K times with continuing timestamps (same addresses) -> >=1M requests for cost runs.
usage: gen_long_trace.py <src> <out> <K>"""
import sys
src, out, K = sys.argv[1], sys.argv[2], int(sys.argv[3])
recs = [l.split() for l in open(src) if l.strip() and not l.startswith("#")]
dt = int(recs[1][3]) - int(recs[0][3]); span = int(recs[-1][3]) + dt
with open(out, "w") as f:
    for k in range(K):
        for r in recs:
            f.write(" ".join([r[0], r[1], r[2], str(int(r[3]) + k * span)] + r[4:]) + "\n")
print(out, len(recs) * K, "records")
