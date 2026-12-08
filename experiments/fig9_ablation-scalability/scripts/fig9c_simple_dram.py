#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 9 (c): bank-level DDR5 model (V0) vs simple DRAM model (V2a: fixed latency L and a device-wide bandwidth cap
B) on CXL-B, read-ratio sweep with mixed traffic. Column width, one panel.

Left axis : throughput vs read ratio - measured (dashed, filled), V0 and V2a (solid, open), triangles
Right axis: simulator wall-clock time per read ratio - bars for V0 and V2a (1M requests, one pinned core, statistics
            collection off, median of 10 sequential runs, whole process). The annotation is the speed-up V0 / V2a.
Lines and bars come from the same runs (bandwidth = requests x 64 B / simulated time). Latency is not plotted: the
measured value is a loaded pointer-chase probe while the simulator reports the mean end-to-end latency.
V2a parameters for CXL-B: L = 19.7 ns (fit to the idle read), B = 38.4 GB/s = 35.8 GiB/s (1 channel x 8 B x DDR5-4800).
Data: reference/data/fig9c_dram_model_cost/cost_10rep.csv, measurements in reference/data/fig9c_dram_model/.
Usage: python3 fig9c_simple_dram.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import COL_W, apply_print_style, plot_measured, plot_sim  # noqa: E402

apply_print_style()

DATA = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig9c_dram_model"
HULK = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig9c_dram_model_cost" / "cost_10rep.csv"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"

VENDOR, COST_DEV, NAME = "cxl_b", "cxlb", "CXL-B"
RS = [round(i / 10, 1) for i in range(1, 10)]
MEAS_C, V0_C, V2A_C = "#000000", "#0072B2", "#D55E00"
V0_BAR, V2A_BAR = "#A6CBE6", "#F0B48C"       # light tints for the sim-time bars
BW_M = "^"
ERR_FS = 6.5


def draw(fig, ax, tag=None, legend=None, prefix=f"{NAME} w/ "):
    """Draw the panel into ax (twin axis created here); returns the plotted values."""
    real = pd.read_csv(DATA / "real_parsed_R11.csv", comment="#")
    real = real[real.vendor == VENDOR].assign(r=lambda x: x.read_ratio.round(1)).set_index("r")
    cost = pd.read_csv(HULK)
    cost = cost[cost.device == COST_DEV].assign(r=lambda x: x.read_ratio.round(1))
    wall = cost.groupby(["variant", "r"]).wall_s.median()
    sim = {v: cost[cost.variant == v].groupby("r").bw_gibs.median() for v in ("V0", "V2a")}   # identical across reps

    meas = real.loc[RS, "total_bw_gibs"]
    err = {v: float(((sim[v][RS] - meas).abs() / meas).mean() * 100) for v in ("V0", "V2a")}
    t0, t2 = wall["V0"][RS], wall["V2a"][RS]
    speed = t0 / t2

    axt = ax.twinx()
    axt.spines["right"].set_visible(True)
    ax.set_zorder(axt.get_zorder() + 1)       # lines above the bars
    ax.patch.set_visible(False)

    w = 0.028
    axt.bar([r - w / 2 for r in RS], t0, width=w, color=V0_BAR, edgecolor="white", linewidth=0.3)
    axt.bar([r + w / 2 for r in RS], t2, width=w, color=V2A_BAR, edgecolor="white", linewidth=0.3)
    axt.set_ylim(0, 48)
    axt.set_yticks([0, 10, 20, 30, 40])
    axt.set_ylabel("Wall-clock time (s)", labelpad=1)

    plot_measured(ax, RS, meas, color=MEAS_C, marker=BW_M)
    plot_sim(ax, RS, sim["V0"][RS], color=V0_C, marker=BW_M)
    plot_sim(ax, RS, sim["V2a"][RS], color=V2A_C, marker=BW_M)
    ax.set_ylim(0, 48)        # headroom so the annotations sit above the V2a plateau (35.8)
    ax.set_yticks([0, 10, 20, 30, 40])
    ax.set_ylabel("Throughput (GiB/s)", labelpad=1)
    ax.set_xlabel(f"Read ratio\n({tag}) Simple DRAM" if tag else "Read ratio")
    ax.set_xticks(RS)
    ax.set_xlim(0.05, 0.95)
    ax.grid(True)

    kw = dict(transform=ax.transAxes, fontsize=ERR_FS, va="bottom", fontweight="bold")
    ax.text(0.03, 0.875, "Avg BW err:", ha="left", color="#333333", **kw)
    ax.text(0.03, 0.78, f"Bank-level {err['V0']:.1f}%", ha="left", color=V0_C, **kw)
    ax.text(0.03 + 0.30, 0.78, f"Simple {err['V2a']:.1f}%", ha="left", color=V2A_C, **kw)
    ax.text(0.97, 0.875, f"Simple-DRAM speedup {speed.mean():.2f}×", ha="right", color="#333333", **kw)
    ax.text(0.97, 0.78, f"({speed.min():.2f}–{speed.max():.2f}×)", ha="right", color="#333333",
            **{**kw, "fontweight": "normal"})

    def line(c, ls, mfc, label):
        return Line2D([0], [0], color=c, linestyle=ls, linewidth=1.1, marker=BW_M, markersize=4.0,
                      markerfacecolor=mfc, markeredgewidth=0.9, label=label)
    real_hw = line(MEAS_C, "--", MEAS_C, "Real HW")
    bank = line(V0_C, "-", "white", f"{prefix}bank-level DRAM")
    simple = line(V2A_C, "-", "white", f"{prefix}simple DRAM")
    t_bank = Patch(facecolor=V0_BAR, edgecolor="white", label="Wall time (bank-level)")
    t_simple = Patch(facecolor=V2A_BAR, edgecolor="white", label="Wall time (simple)")
    blank = Line2D([0], [0], linestyle="none", label=" ")
    # legend fills column-major: col 1 = Real HW / blank, col 2 = bank-level, col 3 = simple
    handles = [real_hw, blank, bank, t_bank, simple, t_simple]
    fig.legend(handles=handles, **{**dict(ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.025),
               columnspacing=0.8, handletextpad=0.3, handlelength=1.6), **(legend or {})})
    return meas, sim, t0, t2, speed, err



def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(COL_W, 1.68))
    ax = fig.add_axes([0.12, 0.214, 0.74, 0.611])   # axes size unchanged, legend gap removed
    meas, sim, t0, t2, speed, err = draw(fig, ax)

    out = out_dir / "fig9c_simple_dram.pdf"
    fig.savefig(out, bbox_inches=None)
    rows = [dict(read_ratio=r, bw_measured_gib=round(meas[r], 3), bw_v0_gib=round(sim["V0"][r], 3),
                 bw_v2a_gib=round(sim["V2a"][r], 3), wall_v0_s=round(t0[r], 3), wall_v2a_s=round(t2[r], 3),
                 speedup=round(speed[r], 3)) for r in RS]
    rows.append(dict(read_ratio="avg", bw_v0_gib=round(err["V0"], 2), bw_v2a_gib=round(err["V2a"], 2),
                     speedup=round(float(speed.mean()), 3)))
    pd.DataFrame(rows).to_csv(out_dir / "fig9c_simple_dram_values.csv", index=False)
    print(f"wrote {out}  err={err}  speedup mean={speed.mean():.3f}")


if __name__ == "__main__":
    main()
