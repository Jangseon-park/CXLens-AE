#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 6: load-latency curves and latency breakdown of two CXL memory expanders. One PDF, text width.

Panels (a)-(e) CXL-A and (f)-(j) CXL-B, latency and throughput vs thread count:
  read | write | mixed 1R1W | load latency x store bandwidth | store latency x load bandwidth
Panels (k), (l): read latency breakdown at saturation for four flit/packing configurations (same latency axis).

Measured = dashed line + filled marker, CXLens = solid line + open marker; circle = latency (left axis), triangle =
throughput (right axis). Latency is the end-to-end latency of the probe class (mixed = average of read and write).
The simulator reports decimal GB/s, which is divided by 1.0737. At one thread the measurement runs only the latency
probe (bandwidth 0), so that point is left out of the average bandwidth error.
Data: reference/data/fig6_load_latency/{cxl_a,cxl_b}_combined.csv and reference/data/fig6kl_latency_breakdown/f8_breakdown.csv.
Usage: python3 fig6_load_latency.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import TEXT_W, apply_print_style, plot_measured, plot_sim  # noqa: E402

apply_print_style()

DATA = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig6_load_latency"
F8 = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig6kl_latency_breakdown" / "f8_breakdown.csv"
F8_T = 20
BAR_LAT_MAX = 2500   # breakdown latency axis (right); throughput axis (left) = Fig 6's 0-40
CONFIGS = [("K1", "68B\non"), ("K2", "68B\noff"), ("K3", "256B\non"), ("K4", "256B\noff")]
SEGS = [("Host side", "#BBBBBB", ["Host Residual", "CXL Ctrl Host Down", "CXL Ctrl Host Up", "Switch Stay"]),
        ("Network link", "#56B4E9", ["Network Link"]),
        ("Ctrl down (M2S)", "#CC79A7", ["CXL Ctrl Dev Down"]),
        ("Ctrl up (S2M)", "#D55E00", ["CXL Ctrl Dev Up"]),
        ("MemCtrl queue", "#009E73", ["Memory Queue"]),
        ("DRAM access", "#0072B2", ["Memory Access"])]
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"

GB_PER_GIB = 1.0737
LAT_C, BW_C = "#0072B2", "#E69F00"
LAT_M, BW_M = "o", "^"
LAT_MAX, BW_MAX = 5000, 40
ERR_FS = 6.5
DEVICES = [("cxl_a", "CXL-A"), ("cxl_b", "CXL-B")]
MODES = [("read", "Read only"), ("write", "Write only"), ("mixed", "Mixed (1R:1W)"),
         ("store_load", "Load lat./Store BW"), ("load_store", "Store lat./Load BW")]
TMAX = 15
XT = [1, 5, 10, 15]
# plotted thread counts (like the switch figure, not every point): keeps the knee at 1-4 and the
# store-latency jump at 4-8 in (e); the values CSV and errors still use every thread count
SAMPLE = [1, 2, 4, 6, 8, 10, 12, 15]


def mape(sim, ref):
    keep = ref > 0
    return float(((sim[keep] - ref[keep]).abs() / ref[keep]).mean() * 100)


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(TEXT_W, 2.35))
    outer = fig.add_gridspec(1, 2, width_ratios=[5, 1.15], wspace=0.20, left=0.085, right=0.938,
                             top=0.81, bottom=0.135)
    gl = outer[0, 0].subgridspec(2, 5, wspace=0.16, hspace=0.50)
    gr = outer[0, 1].subgridspec(2, 1, hspace=0.50)
    axes = np.array([[fig.add_subplot(gl[r, c]) for c in range(5)] for r in range(2)])
    bars = [fig.add_subplot(gr[r, 0]) for r in range(2)]
    f8 = pd.read_csv(F8)
    f8 = f8[f8.threads == F8_T]
    rows = []
    for r, (vend, dev) in enumerate(DEVICES):
        d = pd.read_csv(DATA / f"{vend}_combined.csv")
        d.loc[d.source == "sim", "bw_gib"] /= GB_PER_GIB
        d = d[d.thread_idx <= TMAX]
        for c, (mode, title) in enumerate(MODES):
            ax = axes[r, c]
            ref = d[(d.source == "ref") & (d["mode"] == mode)].sort_values("thread_idx").reset_index(drop=True)
            sim = d[(d.source == "sim") & (d["mode"] == mode)].sort_values("thread_idx").reset_index(drop=True)
            x = ref.thread_idx
            k = x.isin(SAMPLE)
            plot_measured(ax, x[k], ref.latency_ns[k], color=LAT_C, marker=LAT_M)
            plot_sim(ax, x[k], sim.latency_ns[k], color=LAT_C, marker=LAT_M)
            ax.set_ylim(0, LAT_MAX)
            ax.set_xlim(0, TMAX + 1)
            ax.set_xticks(XT)
            ax.tick_params(axis="x", pad=1.5)
            ax.grid(True)
            ax2 = ax.twinx()
            ax2.spines["right"].set_visible(True)
            ax2.spines["top"].set_visible(False)
            plot_measured(ax2, x[k], ref.bw_gib[k], color=BW_C, marker=BW_M)
            plot_sim(ax2, x[k], sim.bw_gib[k], color=BW_C, marker=BW_M)
            ax2.set_ylim(0, BW_MAX)
            if c != 0:
                ax.set_yticklabels([])
            if c != 4:
                ax2.set_yticklabels([])
            tag = "abcdefghij"[r * 5 + c]
            ax.set_xlabel(f"Threads\n({tag})" if r == 1 else f"({tag})", labelpad=0)   # "Threads" on the bottom row only
            if r == 0:
                ax.set_title(title, fontsize=7, fontweight="bold", pad=3)
            le, be = mape(sim.latency_ns, ref.latency_ns), mape(sim.bw_gib, ref.bw_gib)
            if c == 0:
                ax.text(-0.60, 0.5, dev, transform=ax.transAxes, rotation=90, ha="center", va="center",
                        fontsize=8, fontweight="bold")
            if c == 4:
                bx = bars[r]
                rr = f8[f8.device == vend].set_index("config").loc[[kk for kk, _ in CONFIGS]]
                xb, bottom = np.arange(len(CONFIGS)), np.zeros(len(CONFIGS))
                for _n, col, cs in SEGS:
                    v = rr[cs].sum(axis=1).to_numpy()
                    bx.bar(xb, v, 0.66, bottom=bottom, color=col, edgecolor="white", linewidth=0.4, zorder=3)
                    bottom += v
                bx.set_ylim(0, BAR_LAT_MAX)   # own scale so the stages are readable; on the right side
                bx.set_yticks([0, 1000, 2000] + ([3000] if BAR_LAT_MAX >= 3000 else []))
                bx.spines["right"].set_visible(True)
                bx.tick_params(axis="y", pad=1)
                bx.set_xticks(xb, [lab for _, lab in CONFIGS], fontsize=6.5)
                bx.tick_params(axis="x", pad=1, length=0)
                bx.grid(True, axis="y")
                bx2 = bx.twinx()   # throughput on the LEFT, same 0-40 scale/marker as Fig 6 -> one shared label in the middle
                bx2.yaxis.tick_left()
                bx.yaxis.tick_right()   # after twinx(), which resets the host axis to the left
                bx2.spines["left"].set_visible(True)
                bx2.spines["right"].set_visible(False)
                bx2.spines["top"].set_visible(False)
                bx2.plot(xb, rr.bw_gib, linestyle="none", marker=BW_M, markersize=4.0, color=BW_C,
                         markerfacecolor="white", markeredgewidth=0.9, zorder=5)
                bx2.set_ylim(0, BW_MAX)
                bx2.set_yticks([0, 20, 40])
                bx2.tick_params(axis="y", pad=1)
                btag = "kl"[r]
                bx.set_xlabel(f"Flit / packing\n({btag})" if r == 1 else f"({btag})", labelpad=0)
                if r == 0:
                    bx.set_title("Read breakdown", fontsize=7, fontweight="bold", pad=3)
            for i in range(len(ref)):
                rows.append(dict(panel=tag, device=dev, mode=mode, threads=int(x[i]),
                                 lat_real_ns=ref.latency_ns[i], lat_cxlens_ns=sim.latency_ns[i],
                                 bw_real_gib=ref.bw_gib[i], bw_cxlens_gib=round(sim.bw_gib[i], 3)))
            rows.append(dict(panel=tag, device=dev, mode=mode, threads="avg_err_pct",
                             lat_cxlens_ns=round(le, 2), bw_cxlens_gib=round(be, 2)))

    # one axis label per side for both rows (a per-row label does not fit the compact height)
    fig.text(0.038, (axes[0, 0].get_position().y1 + axes[1, 0].get_position().y0) / 2, "Latency (ns)",
             rotation=90, ha="center", va="center", color=LAT_C, fontsize=8)
    xm = (axes[0, 4].get_position().x1 + bars[0].get_position().x0) / 2   # shared throughput label in the middle
    fig.text(xm, (axes[0, 4].get_position().y1 + axes[1, 4].get_position().y0) / 2, "Throughput (GiB/s)",
             rotation=90, ha="center", va="center", color=BW_C, fontsize=8)
    g = "#555555"
    handles = [Line2D([0], [0], color=g, linestyle="--", linewidth=1.0, marker="o", markersize=3.8,
                      markerfacecolor=g, label="Real HW"),
               Line2D([0], [0], color=g, linewidth=1.2, marker="o", markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="CXLens"),
               Line2D([0], [0], color=LAT_C, linewidth=1.5, marker=LAT_M, markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="Latency"),
               Line2D([0], [0], color=BW_C, linewidth=1.5, marker=BW_M, markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="Throughput")]
    yb = (bars[0].get_position().y1 + bars[1].get_position().y0) / 2
    fig.text(bars[0].get_position().x1 + 0.047, yb, "Latency (ns)", rotation=90, ha="center", va="center", fontsize=8)
    # two legends: curve encoding over the Fig 6 block, stage colors over the breakdown block
    # curve legend left-aligned over (a)-(j); stage legend (3 x 2) right-aligned over (k)-(l), may extend left
    fig.legend(handles=handles, ncol=4, loc="upper left", bbox_to_anchor=(axes[0, 0].get_position().x0 - 0.01, 1.0),
               columnspacing=1.4, handletextpad=0.4)
    seg = [Patch(facecolor=c, edgecolor="white", label=n) for n, c, _ in SEGS]
    fig.legend(handles=seg, ncol=3, loc="upper right", bbox_to_anchor=(bars[0].get_position().x1 + 0.01, 1.01),
               fontsize=7, columnspacing=0.8, handletextpad=0.3, handlelength=1.0, labelspacing=0.25)

    out = out_dir / "fig6_load_latency.pdf"
    fig.savefig(out, bbox_inches=None)
    pd.DataFrame(rows).to_csv(out_dir / "fig6_load_latency_values.csv", index=False)
    keep = ["device", "config", "flit", "knob", "threads", "bw_gib", "e2e_lat_ns", "s2m_avg_DRS"] + [c for _, _, cs in SEGS for c in cs]
    f8[keep].round(2).to_csv(out_dir / "fig6_load_latency_breakdown_values.csv", index=False)
    
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
