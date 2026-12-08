#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Read-ratio sweep with per-ratio host windows taken from the real reference (thread-equivalent load):
reads = N(r) * r, writes = N(r) * (1 - r), N(r) = real total_bw x probe_lat / 64 B for that ratio.

usage: wshape_ratio_windows.py <host> <base_cfg.yaml> <out_dir> [--bin BIN] [--jobs 8]
writes <out_dir>/cfg/ws_<r>.yaml and <out_dir>/wshape/<host>_ws_<r>/run.log (same layout as wshape_run.sh).
"""
import argparse, csv, re, subprocess, sys, tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "ref" / "read_ratio_ref.csv"
TR = HERE.parents[3] / "common" / "shared_mixed_traces" / "traces"
BIN = HERE.parents[2] / "build/stand-alone/build_switch/CXL_Universal/bin/CXL_Universal"
RS_DEFAULT = [i / 10 for i in range(1, 10)]  # mixed ratios only; r=0.0/1.0 are the write-only/read-only thread sweeps

ap = argparse.ArgumentParser()
ap.add_argument("host"); ap.add_argument("cfg", type=Path); ap.add_argument("out", type=Path)
ap.add_argument("--bin", default=str(BIN)); ap.add_argument("--jobs", type=int, default=8)
ap.add_argument("--ratios", default=",".join(f"{r:.1f}" for r in RS_DEFAULT), help="comma list of read ratios (default 0.1..0.9)")
ap.add_argument("--pattern", default="sequential", choices=["sequential", "random"],
                help="sequential = R07 mixed_rw_split traces; random = per-ratio uniform-random traces (real cpu_h = MIXED_RAND)")
a = ap.parse_args()
RS = [float(x) for x in a.ratios.split(",")]
if not (TR / "mixedseq_r0.5").exists():
    with tarfile.open(TR.parent / "traces_mixedseq.tar.gz") as t: t.extractall(TR)
base = a.cfg.read_text()
inflight = {float(r["read_ratio"]): float(r["total_bw_gibs"]) * 1.0737e9 * float(r["probe_lat_ns"]) * 1e-9 / 64
            for r in csv.DictReader(open(REF)) if r["host"] == a.host}
(a.out / "cfg").mkdir(parents=True, exist_ok=True)
jobs = []
for r in RS:
    n = inflight[r]; nr, nw = max(round(n * r), 1), max(round(n * (1 - r)), 1)
    s = re.sub(r"^  host_mlp_reads: \d+.*$", f"  host_mlp_reads: {nr}  # real in-flight x r", base, flags=re.M)
    s = re.sub(r"^  host_mlp_writes: \d+.*$", f"  host_mlp_writes: {nw}  # real in-flight x (1-r)", s, flags=re.M)
    cfg = a.out / "cfg" / f"ws_{r:.1f}.yaml"; cfg.write_text(s)
    print(f"r={r:.1f} in-flight {n:5.0f} -> reads {nr:4d} writes {nw:4d}")
    jobs.append((r, cfg))

def gen_random_ratio_trace(path, r, n=262144, ival_ps=596, buf=256 << 20, seed=0xC0FFEE, req=64):
    """Uniform random addresses; request i is a read iff floor((i+1)*r) > floor(i*r) (exact ratio, evenly interleaved)."""
    import random
    rng = random.Random(seed + int(r * 10)); mask = ~(req - 1) & 0xFFFFFFFFFFFFFFFF
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write(f"# mixed random read_ratio={r:.1f} (uniform in {buf >> 20} MiB), n={n}, interval={ival_ps}ps, data_size={req}B\n# cmd addr size tick\n")
        t = 2
        for i in range(n):
            cmd = 0 if int((i + 1) * r) > int(i * r) else 1
            f.write(f"{cmd} 0x{rng.randrange(0, buf) & mask:016x} {req} {t}\n"); t += ival_ps


def run(j):
    r, cfg = j
    d = a.out / "wshape" / f"{a.host}_ws_{r:.1f}"; d.mkdir(parents=True, exist_ok=True)
    if a.pattern == "random":
        tr = a.out / "traces" / f"mixed_random_r{r:.1f}.trace"
        if not tr.exists(): gen_random_ratio_trace(tr, r)
    else:
        tr = TR / f"mixedseq_r{r:.1f}" / f"mixed_rw_split_{r:.1f}_bw100GiB.txt"
    with open(d / "run.log", "w") as log:
        subprocess.run([a.bin, "--config", str(cfg.resolve()), "--trace", str(tr.resolve()), "--result", "bw.txt"],
                       cwd=d, stdout=log, stderr=subprocess.STDOUT, timeout=900)
with ThreadPoolExecutor(a.jobs) as ex: list(ex.map(run, jobs))
print("done ->", a.out / "wshape")
