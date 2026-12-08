#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 9 — Model ablations and simulation speed: redraw from the latest run or from the authors' data and compare with the paper (see README.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import ae  # noqa: E402

ae.plot_main(Path(__file__).resolve().parent, ['fig9ab_shared_queue.py', 'fig9c_simple_dram.py', 'fig9de_scalability.py', 'fig9_ablation_scalability.py'], ['Fig 9', 'Fig 9 (a,b)', 'Fig 9 (c)', 'Fig 9 (d,e)'], flit_raw=False, local_items={"fig9c_dram_model_cost": ["Fig 9", "Fig 9 (c)"], "fig9de_scalability": ["Fig 9", "Fig 9 (d,e)"]})
