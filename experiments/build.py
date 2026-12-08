#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Build the two executables every experiment uses, once, in Release mode:
the trace-driven simulator and the design-test binary (back-invalidation experiments). About one minute on 10 cores."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

SIM = Path(__file__).resolve().parents[1] / "simulator"
TARGETS = [("simulator", SIM / "build/stand-alone", ["-DBUILDTARGET=all"], "CXL_Universal/bin/CXL_Universal"),
           ("design tests", SIM / "design-test", [], "CXL_Universal_DesignTest")]

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
args = ap.parse_args()
for name, src, opts, binary in TARGETS:
    out = src / "out"
    out.mkdir(exist_ok=True)
    print(f"== {name} -> {(out / binary).relative_to(SIM.parent)}", flush=True)
    for cmd in (["cmake", str(src), "-DCMAKE_BUILD_TYPE=Release", *opts], ["cmake", "--build", ".", "-j", str(args.jobs)]):
        with open(out / ("cmake.log" if cmd[1] != "--build" else "make.log"), "w") as log:
            if subprocess.call(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT):
                sys.exit(f"{name}: build failed, see {log.name}")
print("BUILD OK")
