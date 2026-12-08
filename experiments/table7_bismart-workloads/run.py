#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Table VII and Sec. V — BISmart on workload traces: re-run the simulations and compare the data with the authors' data (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.run_main(Path(__file__).resolve().parent, ['bi_robust'], traces=['e9d_kmeans', 'e9d_ycsb_a', 'e9d_ycsb_b', 'e9d_ycsb_c'], need_dt=True)
