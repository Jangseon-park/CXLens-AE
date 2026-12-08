#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Table VI — Vector search and LLM decoding: replay the application traces and compare each cell with the authors' data (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

CELLS = ["milvus_hnsw", "milvus_ivf_flat", "llama_decode_olmoe1b7b_c8", "llama_decode_phi3_c8"]
DEVICES = ["cxla", "cxlb"]


def options(ap):
    ap.add_argument("--traces", help="folder that holds batch_t8/ of the application traces")
    ap.add_argument("--cells", nargs="+", choices=CELLS, default=CELLS, metavar="WORKLOAD", help="workloads to run (default: all four): " + ", ".join(CELLS))
    ap.add_argument("--devices", nargs="+", choices=DEVICES, default=DEVICES, help="devices (default: both)")
    ap.add_argument("--parallel", type=int, default=2, help="cells run at the same time (default 2)")


def traces(args):
    if not args.traces:
        if not args.check:
            sys.exit("run.py: --traces <folder> is required (application traces, see README.md)")
        print("NOTE    application traces are checked with --traces <folder>")
        return []
    root = Path(args.traces).expanduser().resolve()
    return [(f"traces {wl}", (root / "batch_t8" / wl).is_dir(), f"not found in {root}/batch_t8") for wl in args.cells]


def env(args):
    return {"APP_TRACE_ROOT": str(Path(args.traces).expanduser().resolve()), "TAB6_CELLS": " ".join(args.cells),
            "TAB6_DEVICES": " ".join(args.devices), "TAB6_PARALLEL": str(args.parallel)}


ae.run_main(Path(__file__).resolve().parent, ["tab6"], extra_args=options, extra_check=traces, engine_env=env)
