#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 6 — Load–latency curves and latency breakdown of two CXL memory expanders: redraw from the latest run or from the authors' data and compare with the paper (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.plot_main(Path(__file__).resolve().parent, ['fig6_load_latency.py'], ['Fig 6', 'Fig 6 (k,l)'], flit_raw=False)
