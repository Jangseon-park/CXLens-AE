#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 9 (a), (b): per-class queues and credits (multi-ch) vs one shared FIFO and credit pool per direction (shared),
on the link-bound 4-channel device. Column width, two panels.

(a) read latency (left axis, circles) and read throughput (right axis, triangles) vs read ratio
(b) S2M payload efficiency (bars; rollover off = lighter tint) and S2M link utilization (diamonds, lines) vs read ratio
Series: multi-ch / shared x rollover on (solid) / off (dotted). All points are simulated (there is no hardware
reference for this device), so every marker is open. Shaded bands are the gap between shared and multi-ch; the
annotations give its average over read ratios 0.6-0.9, where the S2M link is saturated.
Data: reference/data/fig9ab_credit_pool/ratio_sweep_4ch.csv. Usage: python3 fig9ab_shared_queue.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import COL_W, NEUTRAL_C, apply_print_style, plot_sim  # noqa: E402

apply_print_style()

DATA = Path(__file__).resolve().parents[2] / "reference" / "data" / "fig9ab_credit_pool"
DEFAULT_OUT = Path(__file__).resolve().parents[2] / "out"

VENDOR = "cxl_b"                      # smoother than the CXL-A-based 4ch run (checked 2026-10-10)
R_MIN, R_MAX, GAP_FROM = 0.5, 0.9, 0.6
MULTI_C, SHARED_C = "#0072B2", "#D55E00"
VARIANTS = [("V0_on", MULTI_C, "-"), ("merged_on", SHARED_C, "-"),
            ("V0_off", MULTI_C, ":"), ("merged_off", SHARED_C, ":")]
LAT_M, BW_M, UTIL_M = "o", "^", "D"
MULTI_OFF_C, SHARED_OFF_C = "#8FBBDD", "#EBAA80"   # lighter tints for rollover OFF bars
DARK = {"V0_off": MULTI_C, "merged_off": SHARED_C}
BAR_ORDER = [("V0_on", MULTI_C, "-"), ("V0_off", MULTI_OFF_C, ":"),
             ("merged_on", SHARED_C, "-"), ("merged_off", SHARED_OFF_C, ":")]
ERR_FS = 6.5
LATGAP_C = "#0072B2"
ROWS = []


def avg_gap(d, col, on_off):
    a = d[d.variant == f"merged_{on_off}"].set_index("r")[col]
    b = d[d.variant == f"V0_{on_off}"].set_index("r")[col]
    g = float((a - b)[a.index >= GAP_FROM].mean())
    ROWS.append(dict(metric=col, rollover=on_off, avg_gap_shared_minus_multi=round(g, 3),
                     r_range=f"{GAP_FROM}-{R_MAX}"))
    return g


def gap_note(ax, d, col, on_off, unit, fmt, xy, color, ha="right", extra=None):
    """extra = (col, unit, fmt): a second metric appended on the same line."""
    txt = f"{on_off.upper()}: {fmt.format(avg_gap(d, col, on_off))}{unit}"
    if extra:
        c2, u2, f2 = extra
        txt += f", {f2.format(avg_gap(d, c2, on_off))}{u2}"
    ax.text(*xy, txt, transform=ax.transAxes, fontsize=ERR_FS, fontweight="bold", color=color,
            ha=ha, va="bottom")


def shade(ax, d, col, on_off, color=SHARED_C):
    a = d[d.variant == f"merged_{on_off}"].sort_values("r")
    b = d[d.variant == f"V0_{on_off}"].sort_values("r")
    ax.fill_between(a.r.values, a[col].values, b[col].values, color=color,
                    alpha=(0.18 if on_off == "on" else 0.10) * (1.6 if color == LATGAP_C else 1.0),
                    linewidth=0, zorder=1)


def draw(fig, ax, axp, tags=("a", "b"), legend=None) -> None:
    """Draw (a) and (b) into the given axes; legend = fig.legend overrides (composite figure)."""
    d = pd.read_csv(DATA / "ratio_sweep_4ch.csv")
    d = d[(d.vendor == VENDOR) & d.r.between(R_MIN, R_MAX)].sort_values("r", kind="stable")   # ties: keep file order on every platform
    for _, row in d.iterrows():
        ROWS.append(dict(variant=row.variant, r=row.r, read_lat_ns=row.read_lat, read_bw_gib=row.read_bw,
                         s2m_payload_pct=row.s2m_payload, s2m_util_pct=row.s2m_util))

    # (a) latency + throughput
    ax2 = ax.twinx()
    ax2.spines["right"].set_visible(True)
    for on_off in ("off", "on"):
        shade(ax2, d, "read_bw", on_off)                     # throughput gap: vermillion
        shade(ax, d, "read_lat", on_off, color=LATGAP_C)
    for var, c, ls in VARIANTS:
        g = d[d.variant == var]
        plot_sim(ax, g.r, g.read_lat, color=c, marker=LAT_M, linestyle=ls)
        plot_sim(ax2, g.r, g.read_bw, color=c, marker=BW_M, linestyle=ls)
    ax.set_ylim(500, 2000)
    ax2.set_ylim(10, 25)     # ... throughput in the upper band, gaps easier to see
    ax.set_ylabel("Latency (ns)", labelpad=1)
    ax2.set_ylabel("Throughput (GiB/s)", labelpad=1)
    ax.set_xlabel(f"Read ratio\n({tags[0]}) Read results")
    ax.grid(True)
    # compact gap table (right side, between the latency and throughput bands)
    X_LAB, X_BW, X_LAT, Y0, DY = 0.43, 0.76, 0.97, 0.455, 0.10
    kw = dict(transform=ax2.transAxes, fontsize=ERR_FS, va="bottom")
    ax2.text(X_BW, Y0, "GiB/s", ha="right", color=SHARED_C, **kw)
    ax2.text(X_LAT, Y0, "ns", ha="right", color=LATGAP_C, **kw)
    for i, on_off in enumerate(("on", "off")):
        y = Y0 - (i + 1) * DY
        ax2.text(X_LAB, y, f"{on_off.upper()}:", ha="left", color=SHARED_C, fontweight="bold", **kw)
        ax2.text(X_BW, y, f"{avg_gap(d, 'read_bw', on_off):+.1f}", ha="right", color=SHARED_C, fontweight="bold", **kw)
        ax2.text(X_LAT, y, f"{avg_gap(d, 'read_lat', on_off):+.0f}", ha="right", color=LATGAP_C, fontweight="bold", **kw)

    rs = sorted(d.r.unique())
    w = 0.019
    for k, (var, c, ls) in enumerate(BAR_ORDER):
        g = d[d.variant == var].set_index("r").loc[rs]
        xs = [r + (k - 1.5) * w for r in rs]
        off = ls == ":"
        # rollover OFF: lighter tint + dot hatch (matches the dotted "Rollover OFF" legend line)
        axp.bar(xs, g.s2m_payload, width=w, color=c, edgecolor=DARK[var] if off else c,
                linewidth=0, hatch="....." if off else None, zorder=2)
        axp.bar(xs, g.s2m_payload, width=w, fill=False, edgecolor="white", linewidth=0.3, zorder=2.1)
    for var, c, ls in VARIANTS:
        g = d[d.variant == var]
        plot_sim(axp, g.r, g.s2m_util.clip(upper=100), color=c, marker=UTIL_M, linestyle=ls)
    axp.set_ylim(50, 102)
    axp.set_yticks([50, 60, 70, 80, 90, 100])
    axp.set_ylabel("S2M (%)", labelpad=1)
    axp.set_xlabel(f"Read ratio\n({tags[1]}) S2M link")
    axp.grid(True, axis="y")
    gap_note(axp, d, "s2m_payload", "on", " pp", "{:+.1f}", (0.97, 0.775), SHARED_C)
    gap_note(axp, d, "s2m_payload", "off", " pp", "{:+.1f}", (0.97, 0.635), SHARED_C)

    for a in (ax, axp):
        a.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
        a.set_xlim(0.445, 0.955)   # outermost bars at r +/- 1.5w +/- w/2 must stay inside

    g = "#555555"
    def mk(m, label):
        return Line2D([0], [0], color=g, linestyle="none", marker=m, markersize=4.0,
                      markerfacecolor="white", markeredgewidth=0.9, label=label)
    handles = [Line2D([0], [0], color=MULTI_C, linewidth=1.5, label="Multi-ch"),
               Line2D([0], [0], color=SHARED_C, linewidth=1.5, label="Shared"),
               Line2D([0], [0], color=g, linewidth=1.2, label="Rollover ON"),
               Line2D([0], [0], color=g, linewidth=1.2, linestyle=":", label="Rollover OFF"),
               mk(LAT_M, "Latency"), mk(BW_M, "Throughput"), mk(UTIL_M, "Link util."),
               Patch(facecolor="#999999", edgecolor="white", label="Payload eff.")]
    fig.legend(handles=handles, **{**dict(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.0),
               columnspacing=0.6, handletextpad=0.25, handlelength=1.4, fontsize=6.8), **(legend or {})})



def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(COL_W, 1.55))
    gs = fig.add_gridspec(1, 2, wspace=0.62, left=0.13, right=0.985, top=0.775, bottom=0.277)  # axes size unchanged, legend gap removed
    ax, axp = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    draw(fig, ax, axp)

    out = out_dir / "fig9ab_shared_queue.pdf"
    fig.savefig(out, bbox_inches=None)
    pd.DataFrame(ROWS).to_csv(out_dir / "fig9ab_shared_queue_values.csv", index=False)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
