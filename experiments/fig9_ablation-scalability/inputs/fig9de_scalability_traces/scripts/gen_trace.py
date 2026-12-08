#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Trace of the simulation-speed runs: random uniform addresses over [0, span) (64B aligned), read:write = 2:1 (deterministic per seed), fixed issue interval.
usage: gen_trace.py <out> <n_req> <span_bytes> <seed> [interval_ps=600]   format: cmd(0=R,1=W) addr size tick"""
import random, sys
out, n, span, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); ival = int(sys.argv[5]) if len(sys.argv) > 5 else 600
rng = random.Random(seed); lines = [f"# X2 random trace n={n} span={span} seed={seed} rw=2:1 interval={ival}ps", "# cmd addr size tick"]
t = 2
for i in range(n):
    a = (rng.randrange(span // 64)) * 64; cmd = 0 if rng.random() < 2/3 else 1
    lines.append(f"{cmd} 0x{a:016x} 64 {t}"); t += ival
open(out, "w").write("\n".join(lines) + "\n")
