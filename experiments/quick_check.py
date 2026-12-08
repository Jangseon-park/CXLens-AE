#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Smoke test: for every experiment run `run.py --check` and redraw its figures/tables from the authors' data.

No simulation is run. One line per command; every line should be OK. Use --plots-only before the simulator is built."""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

EXP = Path(__file__).resolve().parent
natural = lambda p: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", p.name)]

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--plots-only", action="store_true", help="skip the run.py --check commands")
args = ap.parse_args()
bad = 0
for d in sorted((p for p in EXP.iterdir() if (p / "README.md").is_file() and p.name != "common"), key=natural):
    cmds = ([["run.py", "--check"]] if (d / "run.py").is_file() and not args.plots_only else []) + \
           ([["plot.py", "--results", "reference_data"]] if (d / "plot.py").is_file() else [])
    for cmd in cmds:
        t = time.time()
        r = subprocess.run([sys.executable, *cmd], cwd=d, capture_output=True, text=True)
        bad += r.returncode != 0
        print(f"{'OK  ' if r.returncode == 0 else 'FAIL'} {d.name:32s} python3 {' '.join(cmd):40s} {time.time() - t:5.1f} s", flush=True)
        if r.returncode:
            print("     " + "\n     ".join((r.stdout + r.stderr).strip().splitlines()[-6:]))
sys.exit(1 if bad else 0)
