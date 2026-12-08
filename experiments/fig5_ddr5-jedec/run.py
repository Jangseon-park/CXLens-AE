#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 5 — DDR5 model against JEDEC timing: re-run the simulations and compare the data with the authors' data (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.run_main(Path(__file__).resolve().parent, ['fig5'], traces=[], need_dt=False)
