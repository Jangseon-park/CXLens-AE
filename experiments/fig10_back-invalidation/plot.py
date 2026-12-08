#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 10 — Cost of back-invalidation: redraw from the latest run or from the authors' data and compare with the paper (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.plot_main(Path(__file__).resolve().parent, ['fig10_back_invalidation.py'], ['Fig 10'], flit_raw=False)
