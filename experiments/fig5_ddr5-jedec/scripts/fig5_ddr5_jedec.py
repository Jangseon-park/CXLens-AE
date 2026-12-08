#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 5: DDR5 model against JEDEC timing. One PDF, column width, single panel.

Latency on the left axis, throughput on the right axis, 4000-8000 MT/s. JEDEC theory = dashed line + filled marker,
CXLens = solid line + open marker; the average error is printed next to each curve.
Data: reference/data/fig5_ddr5/{comparison,throughput_vs_spec}.csv. Usage: python3 fig5_ddr5_jedec.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import COL_W, apply_print_style  # noqa: E402

apply_print_style()

EXP = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig5_ddr5"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"
RATE_MIN, RATE_MAX = 4000, 8000
HIT_COLOR, MISS_COLOR, BW_COLOR = "#0072B2", "#D55E00", "#E69F00"
ANN_FS = 6.5
MS, LW = 3.0, 1.1


def pair(ax, x, theory, sim, color, marker):
    ax.plot(x, theory, color=color, ls="--", lw=LW, marker=marker, markersize=MS, zorder=3)
    ax.plot(x, sim, color=color, ls="-", lw=LW, marker=marker, markersize=MS + 0.6,
            markerfacecolor="white", markeredgewidth=0.9, zorder=4)


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(EXP / "comparison.csv")
    df = df[df.yaml_mbps.between(RATE_MIN, RATE_MAX)]
    hit = df[df.pattern == "row_hit"].sort_values("yaml_mbps")
    miss = df[df.pattern == "row_miss"].sort_values("yaml_mbps")
    bw = pd.read_csv(EXP / "throughput_vs_spec.csv")
    bw = bw[bw.yaml_mbps.between(RATE_MIN, RATE_MAX)].sort_values("yaml_mbps")

    hit_err = (hit.measured_mem_access_ns / hit.theory_row_hit_ns - 1) * 100
    miss_err = (miss.measured_mem_access_ns / miss.theory_row_miss_ns - 1) * 100

    fig = plt.figure(figsize=(COL_W, 1.75))
    ax = fig.add_axes([0.115, 0.22, 0.765, 0.56])
    bx = ax.twinx()

    # latency (left)
    pair(ax, hit.yaml_mbps, hit.theory_row_hit_ns, hit.measured_mem_access_ns, HIT_COLOR, "o")
    pair(ax, miss.yaml_mbps, miss.theory_row_miss_ns, miss.measured_mem_access_ns, MISS_COLOR, "s")
    ax.set_ylim(0, 70)
    ax.set_yticks([0, 20, 40, 60])
    ax.set_ylabel("Latency (ns)", labelpad=1)
    ax.set_xlabel("Data rate (MT/s)", labelpad=1)
    ax.set_xlim(RATE_MIN - 250, RATE_MAX + 250)
    ax.set_xticks(range(4000, 8001, 1000))
    ax.grid(True)

    # throughput (right)
    pair(bx, bw.yaml_mbps, bw.theory_peak_gib_s, bw.measured_gib_s, BW_COLOR, "^")
    bx.set_ylim(0, 80)
    bx.set_yticks([0, 20, 40, 60, 80])
    bx.set_ylabel("Throughput (GiB/s)", labelpad=2)
    bx.grid(False)
    for sp in ("right",):
        bx.spines[sp].set_visible(True)

    # average errors, next to each curve
    ax.text(RATE_MAX, 61, f"Avg. err. {miss_err.mean():+.2f}%", ha="right", va="center",
            fontsize=ANN_FS, color=MISS_COLOR)
    ax.text(RATE_MAX, 9, f"Avg. err. {hit_err.mean():+.2f}%", ha="right", va="center",
            fontsize=ANN_FS, color=HIT_COLOR)
    # throughput errors change sign over the rate range, so the mean of their magnitudes is shown
    bx.text(RATE_MIN - 100, 41, f"Avg. |err.|\n{bw.err_pct.abs().mean():.2f}%", ha="left", va="center",
            fontsize=ANN_FS, color="#B07800")

    h = [Line2D([0], [0], color="#555555", ls="--", lw=LW, marker="o", markersize=MS, label="JEDEC theory"),
         Line2D([0], [0], color="#555555", ls="-", lw=LW, marker="o", markersize=MS + 0.6,
                markerfacecolor="white", markeredgewidth=0.9, label="CXLens"),
         Line2D([0], [0], color=HIT_COLOR, lw=LW, marker="o", markersize=MS, label="Row hit"),
         Line2D([0], [0], color=MISS_COLOR, lw=LW, marker="s", markersize=MS, label="Row miss"),
         Line2D([0], [0], color=BW_COLOR, lw=LW, marker="^", markersize=MS, label="Throughput")]
    fig.legend(handles=h, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.0),
               columnspacing=0.9, handletextpad=0.3, handlelength=1.8)

    out = out_dir / "fig5_ddr5_jedec.pdf"
    fig.savefig(out, bbox_inches=None)
    rows = [dict(metric="row_hit_err_pct", avg=hit_err.mean(), avg_abs=hit_err.abs().mean(), max_abs=hit_err.abs().max()),
            dict(metric="row_miss_err_pct", avg=miss_err.mean(), avg_abs=miss_err.abs().mean(), max_abs=miss_err.abs().max()),
            dict(metric="throughput_err_pct", avg=bw.err_pct.mean(), avg_abs=bw.err_pct.abs().mean(), max_abs=bw.err_pct.abs().max())]
    pd.DataFrame(rows).round(3).to_csv(out_dir / "fig5_ddr5_jedec_values.csv", index=False)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
