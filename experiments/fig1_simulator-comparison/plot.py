#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 1 — Accuracy and speed against other CXL simulators: redraw from the latest run or from the authors' data and compare with the paper (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.plot_main(Path(__file__).resolve().parent, ['fig1_simulator_comparison.py'], ['Fig 1a', 'Fig 1b'], flit_raw=False, local_items={"fig1_simulator_comparison": ["Fig 1a", "Fig 1b"]})
