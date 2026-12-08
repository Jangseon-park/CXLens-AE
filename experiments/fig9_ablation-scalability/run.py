#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 9 — Model ablations and simulation speed: re-run panels (a),(b), or measure the wall-clock panels (c)-(e) (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402


def options(ap):
    ap.add_argument("--timing", nargs="?", const="c,de", choices=["c", "de", "c,de"], metavar="PANELS",
                    help="measure the wall-clock panels instead: c, de, or both (default); Linux only")
    ap.add_argument("--reps-c", type=int, default=10, help="repetitions for panel (c) (default 10, as in the paper)")
    ap.add_argument("--reps-de", type=int, default=3, help="repetitions for panels (d),(e) (default 3, as in the paper)")
    ap.add_argument("--core", type=int, default=2, help="CPU core the measured runs are pinned to (default 2)")
    ap.add_argument("--no-profile", action="store_true", help="skip the perf profile of panel (e)")


def names(args):
    return ["fig9" + p for p in args.timing.split(",")] if args.timing else ["fig9ab"]


def env(args):
    return {"FIG9C_REPS": str(args.reps_c), "FIG9DE_REPS": str(args.reps_de), "FIG9_CORE": str(args.core), "FIG9DE_PROFILE": "0" if args.no_profile else "1"}


ae.run_main(Path(__file__).resolve().parent, names, extra_args=options, engine_env=env)
