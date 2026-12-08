#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 9: model ablations and simulation speed in one text-width row.

(a), (b) shared-queue ablation (fig9ab_shared_queue), (c) simple DRAM model (fig9c_simple_dram), (d), (e) simulation
speed (fig9de_scalability). Each block is drawn by the draw() function of its own script, so data and encodings are
the same as in the single figures.
Usage: python3 fig9_ablation_scalability.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.transforms import Bbox
from matplotlib.lines import Line2D
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
import fig9ab_shared_queue as v1          # noqa: E402
import fig9c_simple_dram as v2a   # noqa: E402
import fig9de_scalability as x2           # noqa: E402
from cxlens_style import TEXT_W, apply_print_style  # noqa: E402

apply_print_style()
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(TEXT_W, 1.9))
    outer = fig.add_gridspec(1, 3, width_ratios=[2.35, 1.35, 2.3], wspace=0.36, left=0.062, right=0.985,
                             top=0.79, bottom=0.345)
    g1 = outer[0, 0].subgridspec(1, 2, wspace=0.95)
    g3 = outer[0, 2].subgridspec(1, 2, wspace=0.50)
    a, b = fig.add_subplot(g1[0, 0]), fig.add_subplot(g1[0, 1])
    c = fig.add_subplot(outer[0, 1])
    d, e = fig.add_subplot(g3[0, 0]), fig.add_subplot(g3[0, 1])
    fig.canvas.draw()

    def top_center(*axs):
        return ((axs[0].get_position().x0 + axs[-1].get_position().x1) / 2, 1.0)

    v1.draw(fig, a, b, tags=("a", "b"),
            legend=dict(ncol=4, bbox_to_anchor=top_center(a, b), fontsize=6.3, columnspacing=0.45,
                        handlelength=1.2, handletextpad=0.25))
    v2a.draw(fig, c, tag="c", prefix="",
             legend=dict(ncol=2, bbox_to_anchor=top_center(c), fontsize=6.5, columnspacing=0.6))
    rows = x2.draw(fig, d, e, tags=("d", "e"))
    c.set_xlabel("Read ratio\n(c) Simple DRAM (CXL-B)")
    # narrower panels than the single figures: shrink in-panel text so annotations do not collide
    # panels are ~1 in wide here: the numeric in-panel annotations of the single figures (gap table,
    # pp notes, error/speedup lines) do not fit -> removed; the numbers go to the caption/text
    for ax in fig.axes:
        for t in list(ax.texts):
            t.remove()
    c.set_xticks([0.1, 0.3, 0.5, 0.7, 0.9])
    e.tick_params(axis="x", labelsize=6, rotation=35, pad=1)
    # (c) legend: drop the spacer used by the single figure; column 1 = lines, column 2 = bars
    lg = fig.legends[1]
    hl = {t.get_text(): h for h, t in zip(lg.legend_handles, lg.get_texts())}
    lg.remove()
    # column-major, 2 rows: (bank-level line / its wall bar), (simple line / its wall bar), (Real HW)
    order = ["bank-level DRAM", "Wall time (bank-level)", "simple DRAM", "Wall time (simple)", "Real HW"]
    # column-major, 2 rows: (bank-level line / its wall bar), (simple line / its wall bar), (Real HW)
    order = ["bank-level DRAM", "Wall time (bank-level)", "simple DRAM", "Wall time (simple)", "Real HW"]
    fig.legend([hl[k] for k in order], order, ncol=3, loc="upper center", bbox_to_anchor=top_center(c),
               fontsize=6.3, columnspacing=0.45, handletextpad=0.25, handlelength=1.2)
    # (d), (e): legends moved out of the panels to the top row, two rows each like the other blocks
    for ax, ncol, loc, x in ((d, 2, "upper left", d.get_position().x0 - 0.045), (e, 3, "upper right", e.get_position().x1 + 0.005)):
        lg = ax.get_legend()
        hs, ls = lg.legend_handles, [t.get_text() for t in lg.get_texts()]
        lg.remove()
        fig.legend(hs, ls, ncol=ncol, loc=loc, bbox_to_anchor=(x, 1.0), fontsize=6.3,
                   columnspacing=0.45, handletextpad=0.25, handlelength=1.2)
    e.set_ylim(0, 80)
    e.set_yticks([0, 20, 40, 60, 80])
    d.set_ylim(0, 42)

    # group labels under the panels (like the switch figure)
    def group(a0, a1, text):
        x0, x1 = a0.get_position().x0, a1.get_position().x1
        fig.add_artist(Line2D([x0, x1], [0.072, 0.072], transform=fig.transFigure, color="#555555", lw=0.6))
        fig.text((x0 + x1) / 2, 0.06, text, ha="center", va="top", fontsize=7.5, fontweight="bold")
    group(a, b, "Shared vs. Per-class queues")
    group(c, c, "Bank-level vs. Simple DRAM")
    group(d, e, "Scalability")

    SHORT = {"Multi-ch": "Per-class", "Rollover ON": "Rollover on", "Rollover OFF": "Rollover off", 
             "Payload eff.": "Payload", "Link util.": "Link util.",
             "bank-level DRAM": "Bank-level", "simple DRAM": "Simple",
             "Wall time (bank-level)": "Wall (bank)", "Wall time (simple)": "Wall (simple)",
             "Hosts only": "Hosts", "Devices only": "Devices", "2-level sw.": "2-level",
             "Scheduling": "Sched.", "Message passing": "Msg. pass.", "CXL model": "CXL", "DRAM model": "DRAM"}
    for lg in fig.legends:
        for t in lg.get_texts():
            t.set_text(SHORT.get(t.get_text(), t.get_text()))

    out = out_dir / "fig9_ablation_scalability.pdf"
    fig.savefig(out, bbox_inches=Bbox.from_bounds(0, 0, *fig.get_size_inches()))   # exact \textwidth page (no tight bbox)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
