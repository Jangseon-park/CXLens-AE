#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Table V — 68 B and 256 B flit formats across PCIe generations: redraw from the latest run or from the authors' data and compare with the paper (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.plot_main(Path(__file__).resolve().parent, ['tab5_flit_format.py'], ['Table V'], flit_raw=True)
