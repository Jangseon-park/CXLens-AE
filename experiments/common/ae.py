# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Shared code of the experiment folders: every run.py calls run_main(), every plot.py calls plot_main()."""
import argparse
import datetime
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parent
EXP = COMMON.parent
ROOT = EXP.parent
SIM = ROOT / "simulator"
REF = EXP / "reference"
BIN = SIM / "build/stand-alone/out/CXL_Universal/bin/CXL_Universal"
DT_BIN = SIM / "design-test/out/CXL_Universal_DesignTest"


def stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def check(traces=(), need_dt=False, need_plot=True, quiet=False, extra=()):
    """Print one line per requirement; return True when all are met."""
    rows = [("simulator source (submodule)", (SIM / "CMakeLists.txt").is_file(), "git submodule update --init --recursive simulator"),
            ("simulator binary", BIN.is_file(), "python3 experiments/build.py")]
    if need_dt:
        rows.append(("design-test binary", DT_BIN.is_file(), "python3 experiments/build.py"))
    for tool in ("bash", "zsh") + (("pdftoppm",) if need_plot else ()):
        rows.append((tool, shutil.which(tool) is not None, "install " + ("poppler-utils" if tool == "pdftoppm" else tool)))
    for mod in ("numpy", "pandas", "matplotlib", "yaml"):
        try:
            __import__(mod); ok = True
        except ImportError:
            ok = False
        rows.append((f"python module {mod}", ok, "uv sync && source .venv/bin/activate   (in the artifact root)"))
    for prefix in traces:
        found = list((EXP / "traces").glob(prefix + "_host*.txt.gz"))
        rows.append((f"traces {prefix}", bool(found), "missing from experiments/traces"))
    rows += list(extra)
    for name, ok, fix in rows:
        if not quiet or not ok:
            print(f"{'OK     ' if ok else 'MISSING'} {name}" + ("" if ok else f"   -> {fix}"))
    return all(ok for _, ok, _ in rows)


def run_main(here, names, traces=(), need_dt=False, extra_args=None, extra_check=None, engine_env=None):
    """Re-run the engine experiments `names`; results go to <here>/results/<timestamp>/.

    names may be a function of the parsed arguments. extra_args(parser) adds options; extra_check(args) returns more
    (name, ok, fix) requirement rows; engine_env(args) returns environment variables for the engine."""
    ap = argparse.ArgumentParser(description="Re-run this experiment and compare the data with the authors' data (see README.md).")
    ap.add_argument("--check", action="store_true", help="only check that everything needed is in place")
    ap.add_argument("--jobs", type=int, default=6, help="parallel simulator runs (default 6)")
    if extra_args:
        extra_args(ap)
    args = ap.parse_args()
    extra = extra_check(args) if extra_check else ()
    if args.check:
        sys.exit(0 if check(traces, need_dt, extra=extra) else 1)
    if not check(traces, need_dt, quiet=True, extra=extra):
        sys.exit(2)
    if callable(names):
        names = names(args)
    out = here / "results" / stamp()
    out.mkdir(parents=True)
    env = dict(os.environ, AE_OUT=str(out), AE_JOBS=str(args.jobs))
    env.update(engine_env(args) if engine_env else {})
    rc = subprocess.call(["bash", str(COMMON / "engine.sh"), *names], env=env)
    summary = (out / "summary.txt").read_text().splitlines() if (out / "summary.txt").exists() else []
    good = sum(1 for line in summary if " PASS" in line or " DONE" in line)
    print(f"\n{good} of {len(summary)} checks passed; results in {out.relative_to(ROOT)}")
    sys.exit(rc)


def _overlay(src, dst):
    for f in src.rglob("*"):
        if f.is_file():
            t = dst / f.relative_to(src); t.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, t)


def plot_main(here, scripts, items, flit_raw=False, local_items=None):
    """Redraw the figures/tables of this experiment and compare them with the authors'.

    scripts: plotting scripts to run, in order; items: the compare.py item names that belong to this experiment;
    local_items: {data folder: [items]} - items drawn from this machine's measurements when a run holds that folder;
    they are reported as REDRAWN / MEASURED instead of being compared with the authors' numbers."""
    ap = argparse.ArgumentParser(description="Redraw from the latest run in results/, or from the authors' data.")
    ap.add_argument("--results", default="latest", help="'latest' (default), 'reference_data' (authors' data), or a results folder")
    args = ap.parse_args()
    if not check(need_plot=True, quiet=True):
        sys.exit(2)
    used = []
    with tempfile.TemporaryDirectory() as tmp:
        view = Path(tmp) / "experiments"
        shutil.copytree(REF, view / "reference")
        shutil.copytree(COMMON / "plotting", view / "common/plotting", ignore=shutil.ignore_patterns("__pycache__"))
        for f in (here / "scripts").glob("*.py"):              # this experiment's own plotting scripts
            shutil.copy2(f, view / "common/plotting" / f.name)
        env = dict(os.environ, SOURCE_DATE_EPOCH="0", FLIT_RAW="/nonexistent", COMPARE_ONLY=";".join(items))
        local = set()
        if args.results != "reference_data":
            runs = [Path(args.results)] if args.results != "latest" else sorted(p for p in (here / "results").glob("*") if p.is_dir())
            if not runs:
                sys.exit("no run found in results/ (use run.py first, or --results reference_data)")
            for run in runs:                                   # later runs override earlier ones
                if (run / "data").is_dir():
                    _overlay(run / "data", view / "reference"); used.append(run.name)
                    local |= {i for folder, names in (local_items or {}).items() if (run / "data/data" / folder).is_dir() for i in names}
                if flit_raw and (run / "tab5/data/raw/runs").is_dir():
                    env["FLIT_RAW"] = str(run / "tab5/data/raw/runs")
        label = "reference_data" if not used else used[-1]
        env["COMPARE_LOCAL_ITEMS"] = ";".join(sorted(local))
        out = view / "out"; out.mkdir()
        for script in scripts:
            arg = [] if script == "tab7_tab8_bismart.py" else [str(out)]
            r = subprocess.run([sys.executable, str(view / "common/plotting" / script), *arg], env=env, capture_output=True, text=True)
            if r.returncode:
                print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(f"{script} failed")
        cmp = subprocess.run([sys.executable, str(view / "common/plotting/compare.py")], env=env, capture_output=True, text=True)
        dest = here / "plots" / f"{label}-{stamp()}"
        dest.mkdir(parents=True)
        for f in list(out.glob("*.pdf")) + list(out.glob("*.csv")) + list(out.glob("*.tex")) + list((out / "gen_bi/tables").glob("*.tex")):
            shutil.copy2(f, dest / f.name)
        (dest / "plot-inputs.txt").write_text("data: " + (", ".join("results/" + u for u in used) if used else "experiments/reference/data (authors' data)") + "\n")
    print(cmp.stdout.strip() or cmp.stderr.strip())
    print(f"written to {dest.relative_to(ROOT)}")
    sys.exit(cmp.returncode)
