#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 6 — Load–latency curves and latency breakdown of two CXL memory expanders: re-run the simulations and compare the data with the authors' data (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.run_main(Path(__file__).resolve().parent, ['fig6', 'fig6kl'], traces=[], need_dt=False)
