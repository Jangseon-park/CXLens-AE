#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 8: memory expander behind a CXL switch (host -> switch -> device). One PDF, text width, five panels.

One host through the switch:
  (a) read-only, (b) write-only: latency (left) and throughput (right) vs threads
  (c) mixed: latency (left) and throughput (right) vs read ratio, 60 threads
Two hosts contending through the switch (mixed 1R1W; Host 0 fixed at 60 threads, Host 1 swept):
  (d) throughput, (e) latency vs Host 1 threads

Measured = dashed line + filled marker, CXLens = solid line + open marker; circle = latency, triangle = throughput.
Measured and simulated points use the same thread counts (1, 10, 20, 30, 40). At one thread the measurement runs only
the latency probe, so its throughput is 0; that point is plotted but left out of the average errors.
Data: reference/data/fig8_switch/. The simulator reports decimal GB/s, which is divided by 1.0737.
Usage: python3 fig8_switch.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import TEXT_W, apply_print_style, plot_measured, plot_sim  # noqa: E402

apply_print_style()

DATA = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig8_switch"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"

GB_PER_GIB = 1.0737
THREADS = [1, 10, 20, 30, 40]
LAT_C, BW_C = "#0072B2", "#E69F00"     # single-host panels: latency blue, throughput amber (paper convention)
H0_C, H1_C = "#009E73", "#D55E00"      # contention panels: Host0 green, Host1 vermillion (CVD-checked)
LAT_M, BW_M = "o", "^"
LAT_MAX, BW_MAX = 4000, 45
ERR_FS = 6.5
ROWS = []     # every plotted point, exported next to the PDF for the writer


def mape(sim, ref):
    sim, ref = pd.Series(list(sim), dtype=float), pd.Series(list(ref), dtype=float)
    keep = ref > 0
    return float(((sim[keep] - ref[keep]).abs() / ref[keep]).mean() * 100)


def err_text(ax, lines):
    ax.text(0.97, 0.04, "\n".join(lines), transform=ax.transAxes, fontsize=ERR_FS,
            ha="right", va="bottom", linespacing=1.1, fontweight="bold")


def single(ax, x, lat_ref, lat_sim, bw_ref, bw_sim, tag, xlabel, title, left, right):
    plot_measured(ax, x, lat_ref, color=LAT_C, marker=LAT_M)
    plot_sim(ax, x, lat_sim, color=LAT_C, marker=LAT_M)
    ax.set_ylim(0, LAT_MAX)
    ax.grid(True)
    ax2 = ax.twinx()
    ax2.spines["right"].set_visible(True)
    ax2.spines["top"].set_visible(False)
    plot_measured(ax2, x, bw_ref, color=BW_C, marker=BW_M)
    plot_sim(ax2, x, bw_sim, color=BW_C, marker=BW_M)
    ax2.set_ylim(0, BW_MAX)
    if left:
        ax.set_ylabel("Latency (ns)", color=LAT_C)
    else:
        ax.set_yticklabels([])
    if right:
        ax2.set_ylabel("Throughput (GiB/s)", color=BW_C)
    else:
        ax2.set_yticklabels([])
    ax.set_xlabel(f"{xlabel}\n({tag}) {title}")   # panel name under the axis, no title (saves height)
    err_text(ax, [f"Lat {mape(lat_sim, lat_ref):.1f}% · BW {mape(bw_sim, bw_ref):.1f}%"])
    for xv, a, b, c, d in zip(x, lat_ref, lat_sim, bw_ref, bw_sim):
        ROWS.append(dict(panel=tag, series="Host0", x_name=xlabel, x=xv, lat_measured_ns=a, lat_cxlens_ns=b,
                         bw_measured_gib=c, bw_cxlens_gib=d))
    ROWS.append(dict(panel=tag, series="Host0", x_name="avg_err_pct", lat_measured_ns=None,
                     lat_cxlens_ns=round(mape(lat_sim, lat_ref), 2), bw_cxlens_gib=round(mape(bw_sim, bw_ref), 2)))


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)

    ts = pd.read_csv(DATA / "thread_sweep_combined.csv")
    ts.loc[ts.source == "sim", "bw_gib"] /= GB_PER_GIB
    ts = ts[ts.thread_idx.isin(THREADS)]
    rr_ref = pd.read_csv(DATA / "read_ratio_ref.csv")
    rr_ref = rr_ref[(rr_ref.host == "cpu_h") & rr_ref.read_ratio.between(0.1, 0.9)].sort_values("read_ratio")
    rr_sim = pd.read_csv(DATA / "read_ratio_sim.csv").sort_values("read_ratio")
    c_ref = pd.read_csv(DATA / "contention_ref.csv")
    c_ref = c_ref[(c_ref.pattern == "mixed_pf_off") & c_ref.p1_threads.isin(THREADS)].sort_values("p1_threads")
    c_sim = pd.read_csv(DATA / "contention_sim.csv")
    c_sim = c_sim[c_sim.pattern == "mixed"].sort_values("p1_threads")

    fig = plt.figure(figsize=(TEXT_W, 1.48))
    outer = fig.add_gridspec(1, 2, width_ratios=[3, 2.02], wspace=0.12,
                             left=0.062, right=0.993, top=0.855, bottom=0.39)
    left = outer[0, 0].subgridspec(1, 3, wspace=0.13)
    right = outer[0, 1].subgridspec(1, 2, wspace=0.40)
    axes = [fig.add_subplot(left[0, i]) for i in range(3)] + [fig.add_subplot(right[0, i]) for i in range(2)]

    # single-host panels in read-ratio order: write-only (0) -> mixed (0.1-0.9) -> read-only (1)
    for i, mode, title, tag in ((0, "write", "Write-only", "a"), (2, "read", "Read-only", "c")):
        r = ts[(ts.source == "ref") & (ts["mode"] == mode)].sort_values("thread_idx")
        s = ts[(ts.source == "sim") & (ts["mode"] == mode)].sort_values("thread_idx")
        single(axes[i], r.thread_idx, r.latency_ns, s.latency_ns, r.bw_gib, s.bw_gib,
               tag, "Threads", title, left=(i == 0), right=(i == 2))
        axes[i].set_xticks(THREADS)

    single(axes[1], rr_ref.read_ratio, rr_ref.probe_lat_ns, rr_sim.read_lat_ns,
           rr_ref.total_bw_gibs, rr_sim.total_bw_gib, "b", "Read ratio", "Mixed",
           left=False, right=False)
    axes[1].set_xticks([0.1, 0.3, 0.5, 0.7, 0.9])

    for ax, col, m, ylab, ymax, tag, title in (
            (axes[3], "bw_gib", BW_M, "Throughput (GiB/s)", BW_MAX, "d", "Throughput"),
            (axes[4], "lat_ns", LAT_M, "Latency (ns)", LAT_MAX, "e", "Latency")):
        errs = []
        for h, c in (("p0", H0_C), ("p1", H1_C)):
            plot_measured(ax, c_ref.p1_threads, c_ref[f"{h}_{col}"], color=c, marker=m)
            plot_sim(ax, c_sim.p1_threads, c_sim[f"{h}_{col}"], color=c, marker=m)
            errs.append(mape(c_sim[f"{h}_{col}"], c_ref[f"{h}_{col}"]))
            k = "lat" if col == "lat_ns" else "bw"
            u = "ns" if k == "lat" else "gib"
            for xv, a, b in zip(c_ref.p1_threads, c_ref[f"{h}_{col}"], c_sim[f"{h}_{col}"]):
                ROWS.append({"panel": tag, "series": "Host0" if h == "p0" else "Host1", "x_name": "Host1 threads",
                             "x": xv, f"{k}_measured_{u}": a, f"{k}_cxlens_{u}": b})
            ROWS.append({"panel": tag, "series": "Host0" if h == "p0" else "Host1", "x_name": "avg_err_pct",
                         f"{k}_cxlens_{u}": round(errs[-1], 2)})
        ax.set_ylim(0, ymax)
        ax.set_xticks(THREADS)
        ax.grid(True)
        if col == "bw_gib":   # shares the throughput axis of (c) right next to it (same 0-45 scale)
            ax.set_yticklabels([])
        else:
            ax.set_ylabel(ylab, labelpad=1)
        ax.set_xlabel(f"Host1 threads\n({tag}) {title}")
        err_text(ax, [f"H0 {errs[0]:.1f}% · H1 {errs[1]:.1f}%"])

    fig.canvas.draw()

    def group(a0, a1, text):
        x0, x1 = a0.get_position().x0, a1.get_position().x1
        y = 0.035
        fig.add_artist(Line2D([x0, x1], [y + 0.075, y + 0.075], transform=fig.transFigure,
                              color="#555555", lw=0.6))
        fig.text((x0 + x1) / 2, y + 0.06, text, ha="center", va="top", fontsize=7.5, fontweight="bold")
    group(axes[0], axes[2], "Single host via CXL switch")
    group(axes[3], axes[4], "Two-host contention via CXL switch")

    g = "#555555"
    handles = [Line2D([0], [0], color=g, linestyle="--", linewidth=1.0, marker="o", markersize=3.8,
                      markerfacecolor=g, label="Real HW"),
               Line2D([0], [0], color=g, linewidth=1.2, marker="o", markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="CXLens"),
               Line2D([0], [0], color=LAT_C, linewidth=1.5, marker=LAT_M, markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="Latency"),
               Line2D([0], [0], color=BW_C, linewidth=1.5, marker=BW_M, markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="Throughput"),
               Line2D([0], [0], color=H0_C, linewidth=1.5, label="Host0"),
               Line2D([0], [0], color=H1_C, linewidth=1.5, label="Host1")]
    fig.legend(handles=handles, ncol=6, loc="upper center", bbox_to_anchor=(0.5, 1.02),
               columnspacing=1.4, handletextpad=0.4)

    out = out_dir / "fig8_switch.pdf"
    fig.savefig(out, bbox_inches=None)
    cols = ["panel", "series", "x_name", "x", "lat_measured_ns", "lat_cxlens_ns", "bw_measured_gib", "bw_cxlens_gib"]
    pd.DataFrame(ROWS).reindex(columns=cols).round(3).to_csv(out_dir / "fig8_switch_values.csv", index=False)
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
