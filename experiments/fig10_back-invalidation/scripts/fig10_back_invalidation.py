#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 10: cost of back-invalidation. One PDF, column width, two panels.

(a) owner re-read cost vs offered background load (log scale): BISnpInv (re-fetch) vs BISnpData (local hit);
    shaded = offered load above the device's achievable bandwidth.
(b) bystander average read latency vs re-fetch load: saturation operating point (solid) and knee (dashed, lighter);
    the annotations give BISnpInv over BISnpData at the highest re-fetch load.
Data: reference/data/fig10_bi_cost/{e8a_benefit_vs_load,e9b_damage}.csv; GB/s is converted to GiB/s.
Usage: python3 fig10_back_invalidation.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import ScalarFormatter

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import COL_W, apply_print_style  # noqa: E402

apply_print_style()

DATA = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig10_bi_cost"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"
GIB = 1e9 / 2**30
C_INV, C_DAT = "#D55E00", "#0072B2"
ANN_FS = 6.5


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    e8 = pd.read_csv(DATA / "e8a_benefit_vs_load.csv")
    e9 = pd.read_csv(DATA / "e9b_damage.csv")

    fig = plt.figure(figsize=(COL_W, 1.55))
    gs = fig.add_gridspec(1, 2, wspace=0.42, left=0.125, right=0.985, top=0.80, bottom=0.30)
    ax, bx = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    # (a) refetch price
    off = e8.offered_bg_GBps.to_numpy() * GIB
    inv, dat = e8.inval_h0_read_lat_ns.to_numpy(), e8.down_h0_read_lat_ns.to_numpy()
    sat = (e8.bg_achieved_GBps * GIB).max()
    ax.axvspan(sat, off.max() * 1.15, color="#EEEEEE", zorder=0, lw=0)
    ax.plot(off, inv, color=C_INV, marker="o", markersize=2.8, lw=1.2, zorder=3)
    ax.plot(off, dat, color=C_DAT, marker="s", markersize=2.8, lw=1.2, zorder=3)
    ax.annotate("", xy=(off[-1], dat[-1] + 80), xytext=(off[-1], inv[-1] - 80),
                arrowprops=dict(arrowstyle="<->", color="#333333", lw=0.8))
    ax.text(off.min() * 0.95, 3500, f"{inv[0]:.0f}$\\to${inv.max():,.0f} ns ($\\approx${inv.max() / inv[0]:.0f}$\\times$)",
            ha="left", va="center", fontsize=ANN_FS, fontweight="bold")   # empty upper-left corner
    ax.set_xscale("log")
    ax.set_xticks([6, 24, 96])
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlim(off.min() * 0.85, off.max() * 1.15)
    ax.set_ylim(0, 3800)                    # AE reference data: the plateau is at 2,970 ns
    ax.set_yticks([0, 1000, 2000, 3000])
    ax.set_ylabel("Owner re-read (ns)", labelpad=1)
    ax.set_xlabel("Offered load (GiB/s, log)\n(a) Refetch price", labelpad=1)
    ax.grid(True)

    # (b) bystander damage
    for op, ls, alpha, ms in (("knee", "--", 0.55, 2.2), ("saturation", "-", 1.0, 2.8)):
        g = e9[e9.operating_point.str.startswith(op)].sort_values("refetch_load_GBps")
        x = g.refetch_load_GBps.to_numpy() * GIB
        bx.plot(x, g.inv_by_lat_ns, color=C_INV, marker="o", markersize=ms, lw=1.2, ls=ls, alpha=alpha, zorder=3)
        bx.plot(x, g.down_by_lat_ns, color=C_DAT, marker="s", markersize=ms, lw=1.2, ls=ls, alpha=alpha, zorder=3)
        d = (g.inv_by_lat_ns.iloc[-1] / g.down_by_lat_ns.iloc[-1] - 1) * 100
        if op == "saturation":
            bx.annotate("", xy=(x[-1], g.down_by_lat_ns.iloc[-1] + 40), xytext=(x[-1], g.inv_by_lat_ns.iloc[-1] - 40),
                        arrowprops=dict(arrowstyle="<->", color="#333333", lw=0.8))
            bx.text(0.04, 0.93, f"Saturation: +{d:.0f}%", transform=bx.transAxes,   # empty upper-left corner
                    ha="left", va="top", fontsize=ANN_FS, fontweight="bold")
        else:
            bx.text(x[-1] - 0.03, g.inv_by_lat_ns.iloc[-1] + 90, f"+{d:.0f}% (knee)", ha="right",
                    fontsize=ANN_FS - 0.5, color="#555555")
    bx.set_ylim(0, 2250)                    # AE reference data: 1,964 ns at saturation
    bx.set_yticks([0, 500, 1000, 1500, 2000])
    bx.set_ylabel("Bystander read (ns)", labelpad=1)
    bx.set_xlabel("Refetch load (GiB/s)\n(b) Bystander damage", labelpad=1)
    bx.grid(True)

    h = [Line2D([0], [0], color=C_INV, marker="o", markersize=3, lw=1.2, label="BISnpInv"),
         Line2D([0], [0], color=C_DAT, marker="s", markersize=3, lw=1.2, label="BISnpData"),
         Line2D([0], [0], color="#777777", lw=1.2, label="Saturation"),
         Line2D([0], [0], color="#777777", lw=1.2, ls="--", alpha=0.6, label="Knee (b)")]
    fig.legend(handles=h, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.0),
               columnspacing=0.9, handletextpad=0.3, handlelength=1.6)

    out = out_dir / "fig10_back_invalidation.pdf"
    fig.savefig(out, bbox_inches=None)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
