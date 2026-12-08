#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 1 (b), bar "CXLens (gem5)": build gem5 with CXLens as its memory device and time the read sweep.

Optional and long: gem5 is cloned and built (10 to 60 minutes, about 10 GB, needs SCons and the build dependencies
of gem5). Steps:
  1. clone gem5 v25.0.0.0 into --gem5-dir (default ./gem5)
  2. apply inputs/fig1b_gem5/gem5-cxlens.patch (the CXLens memory object, its build rules and a traffic-generator setup)
  3. link ../../simulator as ext/cxl_u/cxl_u and build build/X86/gem5.opt
  4. run six offered loads (1 to 32 GiB/s, read-only, 64 B) through gem5's traffic generator on the CXL-B description
     inputs/fig1b_gem5/cxl_b_for_gem5.yaml and compare with the authors' rows (cxlens-cxl_b) of sweep_read_final.csv"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

HERE = Path(__file__).resolve().parent
IN = HERE / "inputs/fig1b_gem5"
TAG = "v25.0.0.0"
LOADS = (1, 4, 8, 16, 24, 32)
SIM_TICKS = 100_000_000      # 100 us of simulated time per load

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--check", action="store_true", help="only check that everything needed is in place")
ap.add_argument("--gem5-dir", type=Path, default=HERE / "gem5", help="where gem5 is cloned and built (default ./gem5)")
ap.add_argument("--jobs", type=int, default=os.cpu_count(), help="parallel compile jobs of the gem5 build")
args = ap.parse_args()
G = args.gem5_dir.resolve()

rows = [("simulator source (submodule)", (ae.SIM / "CMakeLists.txt").is_file(), "git submodule update --init --recursive simulator")]
rows += [(tool, shutil.which(tool) is not None, f"install {tool}") for tool in ("git", "scons")]
rows += [(f.name, f.is_file(), "missing from the artifact") for f in (IN / "gem5-cxlens.patch", IN / "cxl_b_for_gem5.yaml")]
for name, ok, fix in rows:
    if args.check or not ok:
        print(f"{'OK     ' if ok else 'MISSING'} {name}" + ("" if ok else f"   -> {fix}"))
if args.check or not all(ok for _, ok, _ in rows):
    sys.exit(0 if all(ok for _, ok, _ in rows) else 1)

res = HERE / "results" / (ae.stamp() + "-gem5")
res.mkdir(parents=True)


def step(title, cmd, log, cwd=None):
    print(f"== {title}", flush=True)
    with open(res / log, "w") as f:
        if subprocess.call(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT):
            sys.exit(f"{title} failed, see {(res / log).relative_to(ae.ROOT)}")


if not (G / "SConstruct").is_file():
    step(f"cloning gem5 {TAG}", ["git", "clone", "--depth", "1", "--branch", TAG, "https://github.com/gem5/gem5", str(G)], "gem5_clone.log")
if not (G / "src/mem/cxluniversal.cc").is_file():
    step("applying the CXLens patch", ["git", "apply", str(IN / "gem5-cxlens.patch")], "gem5_patch.log", cwd=G)
link = G / "ext/cxl_u/cxl_u"
if not link.exists():
    link.symlink_to(ae.SIM, target_is_directory=True)
gem5 = G / "build/X86/gem5.opt"
step(f"building gem5 with {args.jobs} jobs (log: {(res / 'gem5_build.log').relative_to(ae.ROOT)})",
     ["scons", "build/X86/gem5.opt", f"-j{args.jobs}", "--ignore-style"], "gem5_build.log", cwd=G)

print("== read sweep", flush=True)
new = {}
for bw in LOADS:
    period = max(2, round(64 / (bw * (1 << 30)) * 1e12))          # ps between two 64 B reads
    d = res / f"bw{bw}"; (d / "cxl").mkdir(parents=True)
    (d / "tgen.cfg").write_text(f"STATE 0 100 IDLE\nSTATE 1 {SIM_TICKS} LINEAR 100 0 4294967296 64 {period} {period} 0\nINIT 0\nTRANSITION 0 1 1\nTRANSITION 1 0 1\n")
    t0 = time.perf_counter()
    with open(d / "gem5.log", "w") as f:        # gem5's exit status is not used: the run is complete when stats.txt holds the counters
        subprocess.call([str(gem5), "-d", str(d / "m5out"), "-q", "configs/example/cxlens_tgen_test.py", "--tgen-cfg", str(d / "tgen.cfg"),
                         "--cxl-config", str(IN / "cxl_b_for_gem5.yaml"), "--cxl-result", str(d / "cxl"), "--sim-ticks", str(SIM_TICKS)],
                        cwd=G, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT)
    wall = time.perf_counter() - t0
    st = {}
    if (d / "m5out/stats.txt").is_file():
        for line in open(d / "m5out/stats.txt"):
            p = line.split()
            if len(p) > 1 and p[0].startswith("system.tgen.") and p[0].split(".")[-1] in ("totalReads", "avgReadLatency", "readBW"):
                st[p[0].split(".")[-1]] = float(p[1])
    if len(st) == 3 and st["totalReads"] > 0:
        new[str(bw)] = dict(reads=int(st["totalReads"]), bw=st["readBW"] / (1 << 30), lat=st["avgReadLatency"] / 1000, wall=wall)

ref = {r["offered_bw"]: r for r in csv.DictReader(open(ae.REF / "data/fig1_simulator_comparison/sweep_read_final.csv")) if r["simulator"] == "cxlens-cxl_b"}
with open(res / "gem5_sweep.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["simulator", "mode", "offered_bw", "achieved_bw_gib", "read_lat_ns", "total_reads", "wall_time_s", "sec_per_1k_req"])
    for bw, n in new.items():
        w.writerow(["cxlens-cxl_b", "read", bw, f"{n['bw']:.4f}", f"{n['lat']:.1f}", n["reads"], f"{n['wall']:.2f}", f"{n['wall'] / n['reads'] * 1000:.4f}"])
print(f"{'load':>5} {'reads':>7} {'GiB/s':>8} {'ns':>8} {'wall s':>7}   authors: reads, GiB/s, ns, wall s")
good = 0
for bw in map(str, LOADS):
    r = ref[bw]
    if bw not in new:
        print(f"{bw:>5} no result (see results/…/bw{bw}/gem5.log)"); continue
    n = new[bw]
    ok = abs(n["reads"] / int(r["total_reads"]) - 1) <= 0.001 and abs(n["bw"] / float(r["achieved_bw_gib"]) - 1) <= 0.01
    good += ok
    print(f"{bw:>5} {n['reads']:>7} {n['bw']:>8.4f} {n['lat']:>8.1f} {n['wall']:>7.2f}   {r['total_reads']}, {r['achieved_bw_gib']}, {r['read_lat_ns']}, {r['wall_time_s']}" + ("" if ok else "   <- differs"))
verdict = f"PASS (requests and bandwidth of {good} of {len(LOADS)} loads within 0.1% and 1% of the authors')" if good == len(LOADS) else f"FAIL ({good} of {len(LOADS)} loads agree)"
print(f"fig1b | data/fig1_simulator_comparison/sweep_read_final.csv (CXLens in gem5) | {verdict}")
if "1" in new:
    s1k = new["1"]["wall"] / new["1"]["reads"] * 1000
    print(f"        this machine: {s1k:.3f} s per 1K requests at 1 GiB/s ({3.55 / s1k:.0f}x of TSim4CXL; authors' server: {float(ref['1']['sec_per_1k_req']):.3f} s, {3.55 / float(ref['1']['sec_per_1k_req']):.0f}x)")
    print("        wall time depends on the hardware; it is reported, not compared")
print(f"results in {res.relative_to(ae.ROOT)}")
sys.exit(0 if good == len(LOADS) else 1)
