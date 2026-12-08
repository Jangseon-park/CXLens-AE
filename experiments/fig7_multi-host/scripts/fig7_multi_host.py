#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 7: two hosts sharing one multi-headed device, for three devices. One PDF, column width, three panels.

Host 0 runs at maximum bandwidth while Host 1 adds threads. Measured = dashed line + filled marker, CXLens = solid line
+ open marker, triangle = throughput, color = host. The simulator reports decimal GB/s, which is divided by 1.0737;
the measurements are MiB/s / 1024.
Data: reference/data/fig7_multi_host/{mh_a,mh_b,mh_c}_multihost_sweep.csv. Usage: python3 fig7_multi_host.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import COL_W, apply_print_style, plot_measured, plot_sim  # noqa: E402

apply_print_style()

DATA = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig7_multi_host"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"

GB_PER_GIB = 1.0737
H0_C, H1_C = "#009E73", "#D55E00"      # same as the switch figure's contention panels
BW_M = "^"
BW_MAX = 35
ERR_FS = 6.5
DEVICES = [("mh_a", "MH-CXL-Pooled/Shared-A", "MH-CXL-P/S-A"), ("mh_b", "MH-CXL-Pooled/Shared-B", "MH-CXL-P/S-B"),
           ("mh_c", "MH-CXL-Pooled/Shared-C", "MH-CXL-P/S-C")]


# Host1 thread counts actually measured: A 2, 5, 10, 20, ..., 80; B 2-27 (no 6, 24, 26); C 1-14
SAMPLE = {"mh_a": (2, 5, 10, 20, 30, 40, 50, 60, 70, 80), "mh_b": (2, 3, 5, 7, 10, 15, 20, 27),
          "mh_c": (1, 2, 3, 5, 7, 10, 14)}
XTICKS = {"mh_a": [2, 20, 40, 60, 80], "mh_b": [2, 10, 20, 27], "mh_c": [1, 5, 10, 14]}


def mape(sim, ref):
    return float(((sim - ref).abs() / ref).mean() * 100)


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 3, figsize=(COL_W, 1.55))
    fig.subplots_adjust(left=0.125, right=0.985, top=0.82, bottom=0.27, wspace=0.12)
    rows = []
    for i, (key, name, short) in enumerate(DEVICES):
        ax = axes[i]
        d = pd.read_csv(DATA / f"{key}_multihost_sweep.csv")
        # real Host1 thread counts: the sweep CSV rows are the reference points sorted by Host1 threads
        # (fig7_multi_host_sweep.py); take the counts from the reference file and check the row order
        ref = pd.read_csv(DATA / f"{key}_cross_host_ref.csv")
        ref = ref[ref.p1_thread_num.notna()].sort_values("p1_thread_num").reset_index(drop=True)
        assert len(ref) == len(d) and ((ref.p0_bw_value / 1024 - d.ref_p0_bw).abs() < 1e-6).all(), key
        x = ref.p1_thread_num.astype(int).tolist()
        # plotted points (like the switch figure): dense where contention sets in, sparse on the plateau;
        # the values CSV and errors keep every point
        ki = [j for j, t in enumerate(x) if t in SAMPLE[key] or j == len(x) - 1]
        k = [x[j] for j in ki]
        errs = []
        for h, col_ref, col_sim, c in (("Host0", "ref_p0_bw", "sim_host0_bw", H0_C),
                                       ("Host1", "ref_p1_bw", "sim_host1_bw", H1_C)):
            sim = d[col_sim] / GB_PER_GIB
            plot_measured(ax, k, d[col_ref].iloc[ki], color=c, marker=BW_M)
            plot_sim(ax, k, sim.iloc[ki], color=c, marker=BW_M)
            errs.append(mape(sim, d[col_ref]))
            for xv, a, b in zip(x, d[col_ref], sim):
                rows.append(dict(panel="abc"[i], device=name, host=h, host1_threads=xv,
                                 bw_real_gib=round(a, 3), bw_cxlens_gib=round(b, 3)))
            rows.append(dict(panel="abc"[i], device=name, host=h, host1_threads="avg_err_pct",
                             bw_cxlens_gib=round(errs[-1], 2)))
        ax.set_ylim(0, BW_MAX)
        ax.set_yticks([0, 10, 20, 30])
        ax.set_xlim(0, x[-1] * 1.06)
        ax.set_xticks(XTICKS[key])
        ax.grid(True)
        if i == 0:
            ax.set_ylabel("Throughput (GiB/s)", labelpad=1)
        else:
            ax.set_yticklabels([])
        ax.set_xlabel(f"Host1 threads\n({'abc'[i]}) {short}", fontsize=6.5, labelpad=1)
        ax.tick_params(axis="x", pad=1.5)

    g = "#555555"
    handles = [Line2D([0], [0], color=g, linestyle="--", linewidth=1.0, marker=BW_M, markersize=3.8,
                      markerfacecolor=g, label="Real HW"),
               Line2D([0], [0], color=g, linewidth=1.2, marker=BW_M, markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label="CXLens"),
               Line2D([0], [0], color=H0_C, linewidth=1.5, label="Host0"),
               Line2D([0], [0], color=H1_C, linewidth=1.5, label="Host1")]
    fig.legend(handles=handles, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.02),
               columnspacing=1.0, handletextpad=0.3, handlelength=1.8)

    out = out_dir / "fig7_multi_host.pdf"
    fig.savefig(out, bbox_inches=None)
    pd.DataFrame(rows).to_csv(out_dir / "fig7_multi_host_values.csv", index=False)
    plt.close(fig)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
