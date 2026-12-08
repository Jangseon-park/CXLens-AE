#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 1: CXLens against other CXL simulators on a read-only sweep. Two PDFs (LaTeX composes them as panels a, b):

  fig1_simulator_comparison_a.pdf   bandwidth vs latency (broken axis) with the curve legend
  fig1_simulator_comparison_b.pdf   simulation speed (speed-up bars)

Simulators: CXLens, SimCXL (Cohet), vCXLGen, gem5-CXL and CXLens stand-alone. vCXLGen is plotted for a single injector,
which caps its bandwidth near 4.8 GiB/s.
Data: reference/data/fig1_simulator_comparison. Usage: python3 fig1_simulator_comparison.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib as mpl
import matplotlib.gridspec as gridspec
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import apply_style  # noqa: E402

apply_style(base_font=30)

_ART = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig1_simulator_comparison"
DATA_CSV = _ART / "sweep_read_smooth.csv"
SPEED_CSV = _ART / "sweep_read_final.csv"
CXL_A_STANDALONE_CSV = _ART / "exp007_cxl_a_sweep.csv"
CXL_B_STANDALONE_CSV = _ART / "exp007_cxl_b_sweep.csv"
REF_CXL_A_CSV = _ART / "ref_cxl_a_combined.csv"
REF_CXL_B_CSV = _ART / "ref_cxl_b_combined.csv"
NEWSIM_DIR = _ART
# keeps the post-saturation backbend) but the simulated BW is converted from the meter's decimal GB/s to
GB_PER_GIB = 1.0737
SIMCXL_CSV = NEWSIM_DIR / "simcxl_2ch_sweep.csv"
VCXLGEN_CSV = NEWSIM_DIR / "vcxlgen_tgen_sweep.csv"

_REPO = Path(__file__).resolve().parents[2]
DEFAULT_OUT = _REPO / "contents/figures"

HALO = [pe.Stroke(linewidth=5.0, foreground="white"), pe.Normal()]

SIM_STYLE = {
    "simcxl":   {"color": "#D55E00", "marker": "^", "label": "Cohet",
                 "linestyle": "--", "linewidth": 2.4, "markersize": 10},
    "gem5-cxl": {"color": "#CC79A7", "marker": "D", "label": "gem5-CXL",
                 "linestyle": "--", "linewidth": 2.4, "markersize": 10},
    "vcxlgen":  {"color": "#E69F00", "marker": "v", "label": "vCXLGen",
                 "linestyle": "--", "linewidth": 2.4, "markersize": 10},
}


def exp007(path):
    """EXP007 offered-load sweep with the simulated BW in GiB/s."""
    df = pd.read_csv(path).sort_values("offered_bw_gib_s")
    return df.assign(achieved_bw_gib_s=df.achieved_bw_gib_s / GB_PER_GIB)


def load():
    df = pd.read_csv(DATA_CSV)
    ref_a = pd.read_csv(REF_CXL_A_CSV)
    ref_b = pd.read_csv(REF_CXL_B_CSV)
    df_simcxl = pd.read_csv(SIMCXL_CSV)
    df_vcxl = pd.read_csv(VCXLGEN_CSV)
    return {
        "ref_a": ref_a[(ref_a["source"] == "ref") & (ref_a["mode"] == "read")]
                 .sort_values("thread_idx"),
        "ref_b": ref_b[(ref_b["source"] == "ref") & (ref_b["mode"] == "read")]
                 .sort_values("thread_idx"),
        "cxl_a_sa": pd.read_csv(CXL_A_STANDALONE_CSV).sort_values("offered_bw_gib_s"),
        "cxl_b_sa": pd.read_csv(CXL_B_STANDALONE_CSV).sort_values("offered_bw_gib_s"),
        "gem5": df[df["simulator"] == "gem5-cxl"].sort_values("offered_bw"),
        "simcxl": df_simcxl[df_simcxl["mode"] == "read"].sort_values("offered_bw_gib"),
        "vcxl": df_vcxl[(df_vcxl["mode"] == "read")
                        & (df_vcxl["remote_latency_cyc"] == 1)].sort_values("offered_bw_gib"),
        "speed_1g": pd.read_csv(SPEED_CSV).query("offered_bw == 1").set_index("simulator"),
        "ns_speed": pd.read_csv(NEWSIM_DIR / "sim_speed.csv"),
    }


# ===========================================================================
# (a) BW vs Latency — broken-axis, with the curve legend
# ===========================================================================
def draw_bwlat(d, out_dir):
    fig = plt.figure(figsize=(14.0, 5.8))
    gs = gridspec.GridSpec(1, 2, figure=fig, width_ratios=[1, 3], wspace=0.06,
                           bottom=0.20, top=0.98, left=0.09, right=0.99)
    ax_left = fig.add_subplot(gs[0, 0])    # low BW: 0-5
    ax_right = fig.add_subplot(gs[0, 1])   # high BW: 20-31

    for ax in (ax_left, ax_right):
        ax.plot(d["ref_a"]["bw_gib"], d["ref_a"]["latency_ns"],
                color="#555555", linestyle="--", linewidth=3.0, marker="P",
                markersize=10, markerfacecolor="#555555", markeredgewidth=0,
                zorder=5, alpha=0.8, label="Real HW (CXL-A)")
        ax.plot(d["ref_b"]["bw_gib"], d["ref_b"]["latency_ns"],
                color="#222222", linestyle="-", linewidth=3.0, marker="*",
                markersize=12, markerfacecolor="#222222", markeredgewidth=0,
                zorder=5, alpha=0.8, label="Real HW (CXL-B)")
        ax.plot(d["cxl_a_sa"]["achieved_bw_gib_s"], d["cxl_a_sa"]["e2e_latency_ns"],
                color="#009E73", marker="s", markersize=10, linestyle="-",
                linewidth=3.0, markerfacecolor="white", markeredgewidth=2.0,
                zorder=4, path_effects=HALO, label="CXLens (CXL-A)")
        s = SIM_STYLE["simcxl"]
        ax.plot(d["simcxl"]["read_bw_gib"], d["simcxl"]["read_lat_ns"],
                color=s["color"], marker=s["marker"], markersize=s["markersize"],
                linestyle=s["linestyle"], linewidth=s["linewidth"],
                markerfacecolor="white", markeredgewidth=2.0, zorder=4,
                path_effects=HALO, label=s["label"])
        ax.plot(d["cxl_b_sa"]["achieved_bw_gib_s"], d["cxl_b_sa"]["e2e_latency_ns"],
                color="#0072B2", marker="s", markersize=10, linestyle="-",
                linewidth=3.0, markerfacecolor="white", markeredgewidth=2.0,
                zorder=4, path_effects=HALO, label="CXLens (CXL-B)")
        s = SIM_STYLE["gem5-cxl"]
        ax.plot(d["gem5"]["achieved_bw_gib"], d["gem5"]["read_lat_ns"],
                color=s["color"], marker=s["marker"], markersize=s["markersize"],
                linestyle=s["linestyle"], linewidth=s["linewidth"],
                markerfacecolor="white", markeredgewidth=2.0, zorder=4,
                path_effects=HALO, label=s["label"])
        s = SIM_STYLE["vcxlgen"]
        ax.plot(d["vcxl"]["achieved_bw_gib"], d["vcxl"]["latency_ns"],
                color=s["color"], marker=s["marker"], markersize=s["markersize"],
                linestyle=s["linestyle"], linewidth=s["linewidth"],
                markerfacecolor="white", markeredgewidth=2.0, zorder=4,
                path_effects=HALO, label=s["label"])
        ax.grid(True, linewidth=0.4, alpha=0.4)
        ax.set_axisbelow(True)
        ax.set_ylim(0, 3500)

    ax_left.set_xlim(0, 5)
    ax_left.set_ylabel("Read Latency (ns)")
    ax_left.spines[["top", "right"]].set_visible(False)
    ax_right.set_xlim(20, 31)
    ax_right.spines[["top", "left"]].set_visible(False)
    ax_right.tick_params(left=False, labelleft=False)

    # broken-axis diagonal marks
    dd = 0.015
    kw = dict(transform=ax_left.transAxes, color="k", clip_on=False, linewidth=1.5)
    ax_left.plot((1 - dd, 1 + dd), (-dd, +dd), **kw)
    ax_left.plot((1 - dd, 1 + dd), (1 - dd, 1 + dd), **kw)
    kw.update(transform=ax_right.transAxes)
    ax_right.plot((-dd, +dd), (-dd, +dd), **kw)
    ax_right.plot((-dd, +dd), (1 - dd, 1 + dd), **kw)

    fig.text(0.54, 0.045, "Throughput (GiB/s)", ha="center", fontsize=30)
    handles, labels = ax_left.get_legend_handles_labels()
    fig.legend(handles, labels, fontsize=20, ncol=4, loc="upper center",
               bbox_to_anchor=(0.5, 1.15), frameon=False, handlelength=2.4,
               columnspacing=1.0, handletextpad=0.4)

    out = out_dir / "fig1_simulator_comparison_a.pdf"
    fig.savefig(out, bbox_inches="tight", pad_inches=0.05)
    fig.savefig(out.with_suffix(".png"), dpi=120, bbox_inches="tight",
                pad_inches=0.05)
    plt.close(fig)
    print(f"wrote {out}")


# ===========================================================================
# (b) Simulation speed — speedup bars
# ===========================================================================
def draw_speed(d, out_dir):
    s1g = d["speed_1g"]
    # 30,000 reads, wall 0.50 s incl. startup). Shown as Table I's 0.017 s/1K (= 58,824 req/s) so the
    # figure and the table agree. The submitted version used EXP007 (0.5 GiB/s, 10k req, machine not
    # recorded): 0.027 s/1K, 131x.
    # AE reference (2026-12-07): re-measured with the AE simulator source on the same machine and method
    # (30,000 reads, whole-process wall 0.61 s, median of five runs pinned to one core) = 0.0203 s/1K.
    standalone = float(s1g.loc["cxlens-standalone", "sec_per_1k_req"])   # 0.0203 s/1K = 49,261 req/s (Table I)
    gem5 = float(s1g.loc["cxlens-cxl_b", "sec_per_1k_req"])
    vcxl_wall = float(d["ns_speed"][d["ns_speed"]["simulator"].str.startswith("vCXLGen")
                      & (d["ns_speed"]["offered_bw_gib"] == 1)]["wall_time_s"].iloc[0])
    vcxl = vcxl_wall / (1674 / 1000)   # same TrafficGen trace: 1674 reqs @ 1 GiB/s

    labels = ["CXLens\n(standalone)", "CXLens\n(gem5)", "Cohet\n(gem5)",
              "gem5-CXL\n(gem5)", "vCXLGen\n(gem5)", "TSim4CXL\n(standalone)"]
    vals = [standalone, gem5,
            float(s1g.loc["cxl-dmsim", "sec_per_1k_req"]),   # Cohet == CXL-DMSim wall
            float(s1g.loc["gem5-cxl", "sec_per_1k_req"]), vcxl, 3.550]  # TSim4CXL paper
    colors = ["#009E73", "#0072B2", "#D55E00", "#CC79A7", "#E69F00", "#AA3377"]
    tsim = 3.550                                     # TSim4CXL s/1kreq baseline
    speedup = [tsim / v for v in vals]

    fig, ax = plt.subplots(figsize=(14.0, 4.4))
    x = np.arange(len(speedup))
    ax.bar(x, speedup, 0.6, color=colors, edgecolor="#333333", linewidth=0.5,
           zorder=3)
    for i, v in enumerate(speedup):
        ax.text(x[i], v + max(speedup) * 0.02, f"{v:.0f}x", ha="center",
                va="bottom", fontsize=28, fontweight="bold",
                color="#333333" if i < len(speedup) - 1 else "#AA0000")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=24)
    ax.set_ylabel("Speedup")
    ax.set_ylim(0, max(speedup) * 1.15)
    ax.grid(True, axis="y", linewidth=0.4, alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)

    out = out_dir / "fig1_simulator_comparison_b.pdf"
    fig.savefig(out, bbox_inches="tight", pad_inches=0.05)
    fig.savefig(out.with_suffix(".png"), dpi=120, bbox_inches="tight",
                pad_inches=0.05)
    plt.close(fig)
    print(f"wrote {out}")


def main():
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    d = load()
    draw_bwlat(d, out_dir)
    draw_speed(d, out_dir)


if __name__ == "__main__":
    main()
