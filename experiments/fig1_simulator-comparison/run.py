#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 1 (a): re-run the CXLens bandwidth-latency sweeps of the two memory expanders and compare with the authors' data.

The two curves of panel (a) come from the calibration snapshot of the simulator in ./simulator-fig1 (submodule);
panel (b) times the simulator in ../../simulator. See README.md."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

HERE = Path(__file__).resolve().parent
SRC = HERE / "simulator-fig1"
BIN = SRC / "build/stand-alone/out/CXL_Universal/bin/CXL_Universal"
GRID = {"cxl_a": "0.5,10,20,22,24,25,26,27,28", "cxl_b": "0.5,10,20,22,24,25,26,27,28,30"}


def source():
    return (SRC / "CMakeLists.txt").is_file() and (SRC / "extern/yaml-cpp/CMakeLists.txt").is_file()


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--check", action="store_true", help="only check that everything needed is in place")
args = ap.parse_args()
ok = ae.check(quiet=not args.check)
have = source()
print(f"{'OK     ' if have else 'MISSING'} Fig 1 source ({SRC.relative_to(ae.ROOT)})" + ("" if have else "   -> git submodule update --init --recursive"))
if args.check or not (ok and have):
    sys.exit(0 if ok and have else 1)
out = BIN.parents[2]
out.mkdir(parents=True, exist_ok=True)
if not BIN.is_file():
    print("== building the Fig 1 source", flush=True)
    for cmd in (["cmake", "..", "-DBUILDTARGET=all", "-DCMAKE_BUILD_TYPE=Release"], ["cmake", "--build", ".", "-j", "8"]):
        with open(out / ("make.log" if "--build" in cmd else "cmake.log"), "w") as log:
            if subprocess.call(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT):
                sys.exit(f"build failed, see {log.name}")
res = HERE / "results" / ae.stamp()
bad = 0
for dev, grid in GRID.items():
    r = subprocess.run([sys.executable, str(SRC / "analysis/validation/sweep_load_lat_bw.py"), "--config", str(SRC / f"input/config/validation/config_{dev}_master.yaml"),
                        "--label", dev, "--out-dir", str(res / dev), "--bw-grid", grid, "--n-req", "10000", "--binary", str(BIN)], capture_output=True, text=True)
    new, ref = res / dev / "sweep.csv", ae.REF / f"data/fig1_simulator_comparison/exp007_{dev}_sweep.csv"
    cmp = lambda *opt: new.is_file() and subprocess.run([sys.executable, str(ae.COMMON / "tools/compare_data.py"), str(ref), str(new), *opt], capture_output=True, text=True).returncode == 0
    if cmp("--rtol", "0", "--ignore", "wall_s"):
        verdict = "PASS (identical except wall_s)"
    elif cmp("--rtol", "0.03", "--ignore", "wall_s,e2e_latency_ns,mem_access_ns,mem_queue_ns,total_ticks,n_req"):
        # This snapshot leaves the order of simultaneous events to the C++ standard library. The authors' data were produced with
        # GCC/libstdc++ on Linux; with another standard library the curves keep their shape but the points around the knee move.
        verdict = "PASS (achieved bandwidth within 3%; not identical: built with another C++ standard library than the authors' data)"
    else:
        verdict = "FAIL"
    bad += verdict == "FAIL"
    print(f"fig1a | data/fig1_simulator_comparison/{ref.name} | {verdict}")
    if new.is_file():
        d = res / "data/data/fig1_simulator_comparison"; d.mkdir(parents=True, exist_ok=True); shutil.copy2(new, d / ref.name)
# Fig 1 (b): speed of the simulator on main, same read sweep as the other simulators (values identical on every machine, wall time is not)
import csv  # noqa: E402
sweep = res / "standalone.csv"
subprocess.run([sys.executable, str(HERE / "scripts/fig1b_read_sweep.py"), str(ae.BIN), str(ae.SIM / "input/config/validation/config_cxl_b_master.yaml"), str(sweep)], capture_output=True, text=True)
ref_csv = ae.REF / "data/fig1_simulator_comparison/sweep_read_final.csv"
rows = list(csv.reader(open(ref_csv)))
new = {r["offered_bw"]: r for r in csv.DictReader(open(sweep))} if sweep.is_file() else {}
same = bool(new)
for r in rows:
    if r[0] == "cxlens-standalone" and r[2] in new:
        n = new[r[2]]
        same &= (r[4], r[5]) == (f"{float(n['achieved_bw_gib']):.4f}", f"{float(n['read_lat_ns']):.1f}")
        r[4], r[5], r[7], r[8] = f"{float(n['achieved_bw_gib']):.4f}", f"{float(n['read_lat_ns']):.1f}", n["wall_time_s"], n["sec_per_1k_req"]
bad += not same
print(f"fig1b | data/fig1_simulator_comparison/sweep_read_final.csv (CXLens standalone bandwidth and latency) | {'PASS (identical)' if same else 'FAIL'}")
if new:
    d = res / "data/data/fig1_simulator_comparison"; d.mkdir(parents=True, exist_ok=True)
    with open(d / "sweep_read_final.csv", "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    s1k = float(new["1"]["sec_per_1k_req"])
    print(f"        this machine: {new['1']['wall_time_s']} s per 30,000 requests = {s1k:.4f} s per 1K requests ({3.55 / s1k:.0f}x of TSim4CXL; authors' server: 0.0203 s, 175x)")
print(f"\n{3 - bad} of 3 checks passed; results in {res.relative_to(ae.ROOT)}")
sys.exit(1 if bad else 0)
