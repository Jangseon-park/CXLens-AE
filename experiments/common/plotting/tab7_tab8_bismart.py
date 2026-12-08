#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Tables VII and VIII and the Sec. V numbers of BISmart, from reference/data/shared_bi_package.

  tab_bi_workloads.tex   BISnpInv / BISnpData / BISmart on four workload traces (Table VII)
  tab_bi_sf_sweep.tex    snoop-filter capacity sweep (Table VIII)
It also draws stand-alone figures of the same data. Bandwidths in the CSV files are decimal GB/s and are converted to
GiB/s; latencies are ns. Every number is read from the CSV files; percentages are computed here.
Output: out/gen_bi/{tables,figs}/. Usage: python3 tab7_tab8_bismart.py"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cxlens_style import apply_style  # noqa: E402

ART = Path(__file__).resolve().parents[2] / "reference" / "data" / "shared_bi_package"

OUT = Path(__file__).resolve().parents[2] / "out" / "gen_bi"  # AE: was results/bi_paper_draft
FIGS, TABS = OUT / "figs", OUT / "tables"
for d in (FIGS, TABS):
    d.mkdir(parents=True, exist_ok=True)

GIB = 1e9 / 2**30    # GB/s (decimal, CSV) -> GiB/s (all outputs)

# palette (Okabe-Ito, consistent with the rest of the paper)
C_INV = "#D55E00"    # BISnpInv  (vermillion)
C_DAT = "#0072B2"    # BISnpData (blue)
C_SEL = "#009E73"    # selective (green)
C_GRY = "#999999"


def rows(name):
    with open(ART / name) as f:
        return list(csv.DictReader(f))


# ===========================================================================
# FIG E8a — re-fetch price vs load
# ===========================================================================
# Half-column pair (Fig 13a/b): canvas 4.2 in -> x0.393 at the 1.65-in panel
HALF_DPI = int(round(300 * 1.65 / 4.2))


def fig_e8a():
    r = rows("e8a_benefit_vs_load.csv")
    off = np.array([float(x["offered_bg_GBps"]) for x in r]) * GIB
    inv = np.array([float(x["inval_h0_read_lat_ns"]) for x in r])
    dat = np.array([float(x["down_h0_read_lat_ns"]) for x in r])
    ach = np.array([float(x["bg_achieved_GBps"]) for x in r]) * GIB

    apply_style(base_font=19)
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    # shade the region where offered exceeds what the device can achieve
    sat = ach.max()
    ax.axvspan(sat, off.max() * 1.1, color="#EEEEEE", zorder=0)
    # (half-column: shaded region explained in body text, no in-figure note)
    ax.plot(off, inv, color=C_INV, marker="o", ms=7, lw=2.4,
            label="BISnpInv (refetch)")
    ax.plot(off, dat, color=C_DAT, marker="s", ms=7, lw=2.4,
            label="BISnpData (local hit)")
    # Annotation matches the PLOTTED curve (per-re-read average), so the
    # numbers agree with what the reader sees: idle 220 -> ~2,390 ns (~11x).
    # (The per-refetch figure 244 -> ~3,035 ns (12x) = benefit_per_refetch_ns
    #  column; if quoted, it belongs in prose/caption, not on the figure.)
    ax.annotate("", xy=(off[-1], dat[-1] + 60), xytext=(off[-1], inv[-1] - 60),
                arrowprops=dict(arrowstyle="<->", color="#333333", lw=1.6))
    ax.text(off[-1] * 0.82, 1250,
            f"{inv[0]:.0f} $\\to$ $\\sim${inv.max():,.0f} ns\n"
            f"($\\approx${inv.max() / inv[0]:.0f}$\\times$)",
            ha="right", fontsize=16, fontweight="bold")
    ax.set_xscale("log")
    ax.set_xticks([6, 24, 96])
    ax.get_xaxis().set_major_formatter(plt.ScalarFormatter())
    ax.set_xlabel("Offered load (GiB/s, log)")
    ax.set_ylabel("Owner re-read cost (ns)")
    ax.set_ylim(0, 2700)
    ax.grid(True, which="both", linewidth=0.4, alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", frameon=False, fontsize=16)
    fig.savefig(FIGS / "fig_bi_e8a_benefit.pdf", bbox_inches="tight",
                pad_inches=0.06)
    fig.savefig(FIGS / "fig_bi_e8a_benefit_preview.png", dpi=HALF_DPI,
                bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


# ===========================================================================
# FIG E9b calibration — load-latency knee + operating points
# ===========================================================================
def fig_e9b_calibration():
    r = rows("e9b_calibration.csv")
    bw = np.array([float(x["bystander_bw_GBps"]) for x in r]) * GIB
    lat = np.array([float(x["bystander_lat_ns"]) for x in r])

    apply_style(base_font=19)
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    ax.plot(bw, lat, color=C_DAT, marker="o", ms=8, lw=2.6)
    knee, satn = bw[-2], bw[-1]        # S3200 (knee), S3000 (saturation onset)
    ax.annotate(f"knee operating point\n({knee:.1f} GiB/s)",
                xy=(knee, lat[-2]), xytext=(knee - 5.2, lat[-2] + 60),
                fontsize=14, ha="center",
                arrowprops=dict(arrowstyle="->", color="#555555", lw=1.4))
    ax.annotate(f"saturation onset\n({satn:.1f} GiB/s)",
                xy=(satn, lat[-1]), xytext=(satn - 3.4, lat[-1] + 10),
                fontsize=14, ha="right",
                arrowprops=dict(arrowstyle="->", color="#555555", lw=1.4))
    ax.set_xlabel("Bystander offered load (GiB/s, coherence base P = 4 $\\mu$s)")
    ax.set_ylabel("Bystander read lat. (ns)")
    ax.grid(True, linewidth=0.4, alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(FIGS / "fig_bi_e9b_calibration.pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ===========================================================================
# FIG E9b damage — bystander collateral damage at 2 operating points
# ===========================================================================
def fig_e9b_damage():
    r = rows("e9b_damage.csv")
    knee = [x for x in r if x["operating_point"].startswith("knee")]
    satn = [x for x in r if x["operating_point"].startswith("saturation")]

    def series(sub, col):
        load = np.array([float(x["refetch_load_GBps"]) for x in sub]) * GIB
        return load, np.array([float(x[col]) for x in sub])

    apply_style(base_font=19)
    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    x_s, inv_s = series(satn, "inv_by_lat_ns")
    _, dat_s = series(satn, "down_by_lat_ns")
    x_k, inv_k = series(knee, "inv_by_lat_ns")
    _, dat_k = series(knee, "down_by_lat_ns")
    ax.plot(x_s, inv_s, color=C_INV, marker="o", ms=7, lw=2.6,
            label="BISnpInv")
    ax.plot(x_s, dat_s, color=C_DAT, marker="s", ms=7, lw=2.6,
            label="BISnpData")
    ax.plot(x_k, inv_k, color=C_INV, marker="o", ms=5, lw=1.8, ls="--",
            alpha=0.55, label="_nolegend_")
    ax.plot(x_k, dat_k, color=C_DAT, marker="s", ms=5, lw=1.8, ls="--",
            alpha=0.55, label="_nolegend_")
    # operating-point deltas (computed from the CSV, shown as annotations)
    d_sat = (inv_s[-1] / dat_s[-1] - 1) * 100      # +195%
    d_knee = (inv_k[-1] / dat_k[-1] - 1) * 100     # +17%
    bw_i = float(satn[-1]["inv_by_bw_GBps"]) * GIB
    bw_d = float(satn[-1]["down_by_bw_GBps"]) * GIB
    ax.annotate("", xy=(x_s[-1], dat_s[-1] + 40), xytext=(x_s[-1], inv_s[-1] - 40),
                arrowprops=dict(arrowstyle="<->", color="#333333", lw=1.6))
    ax.text(x_s[-1] - 0.02, (inv_s[-1] + dat_s[-1]) / 2,
            f"+{d_sat:.0f}%", ha="right", fontsize=17, fontweight="bold")
    ax.text(x_k[-1] - 0.02, inv_k[-1] + 55, f"+{d_knee:.0f}%",
            ha="right", fontsize=16, color="#555555", zorder=6,
            bbox=dict(boxstyle="round,pad=0.12", facecolor="white",
                      edgecolor="none", alpha=0.85))
    ax.set_xlabel("Refetch load (GiB/s)")
    ax.set_ylabel("Bystander avg.\nread latency (ns)")
    ax.grid(True, linewidth=0.4, alpha=0.4)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", frameon=False, fontsize=16)
    fig.savefig(FIGS / "fig_bi_e9b_damage.pdf", bbox_inches="tight",
                pad_inches=0.06)
    fig.savefig(FIGS / "fig_bi_e9b_damage_preview.png", dpi=HALF_DPI,
                bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


# ===========================================================================
# FIG E10 — 4 workloads x 3 schemes (normalized bars)
# ===========================================================================
WL_ORDER = ["kmeans", "ycsb_c", "ycsb_b", "ycsb_a"]
WL_LABEL = {"kmeans": "kmeans", "ycsb_c": "ycsb\\_c",
            "ycsb_b": "ycsb\\_b", "ycsb_a": "ycsb\\_a"}
SCHEMES = [("inv", "Static BISnpInv", C_GRY),
           ("data", "Static BISnpData", "#E69F00"),
           ("selective", "Selective (ours)", C_DAT)]


def load_e10():
    d = {}
    for x in rows("e10_summary.csv"):
        d[(x["workload"], x["scheme"])] = x
    return d


def fig_e10():
    d = load_e10()
    apply_style(base_font=18)
    fig, axes = plt.subplots(1, 2, figsize=(14.0, 4.6))
    metrics = [("total_snoops", "Total BI snoops (norm. to Inv)"),
               ("h0_device_sent", "Owner device fetches (norm. to Inv)")]
    x = np.arange(len(WL_ORDER))
    w = 0.26
    for ax, (col, title) in zip(axes, metrics):
        for i, (key, label, color) in enumerate(SCHEMES):
            vals = [float(d[(wl, key)][col]) / float(d[(wl, "inv")][col])
                    for wl in WL_ORDER]
            b = ax.bar(x + (i - 1) * w, vals, w, color=color,
                       edgecolor="#333333", lw=0.5, label=label, zorder=3)
            yoff = 0.02 if key != "selective" else 0.10
            for xi, v in zip(x + (i - 1) * w, vals):
                if abs(v - 1.0) > 0.03:
                    ax.text(xi, v + yoff, f"{v:.2f}", ha="center",
                            va="bottom", fontsize=13)
        ax.axhline(1.0, color="#555555", ls=(0, (2, 2)), lw=1.2, zorder=2)
        ax.set_xticks(x)
        ax.set_xticklabels([WL_LABEL[wl].replace("\\_", "_") for wl in WL_ORDER])
        ax.set_ylim(0, 1.75)
        ax.set_title(title, fontsize=18)
        ax.grid(True, axis="y", linewidth=0.4, alpha=0.4)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Relative to static BISnpInv")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False,
               fontsize=15, bbox_to_anchor=(0.5, 1.10))
    fig.savefig(FIGS / "fig_bi_e10_selective.pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


# ===========================================================================
# TABLE — master workload table (E9d unlimited + E10 selective)
# ===========================================================================
def pct(new, base):
    return (float(new) / float(base) - 1.0) * 100.0


def pct0(new, base):
    """Whole-percent string; avoids the ugly '-0%' for tiny negatives."""
    v = round(pct(new, base))
    return f"{v:+.0f}\\%" if v != 0 else "+0\\%"


def tab_workloads():
    d = load_e10()
    body = []
    share = {"kmeans": "single-writer P--C", "ycsb_c": "lock-mediated",
             "ycsb_b": "lock-mediated", "ycsb_a": "lock-mediated"}
    for wl in WL_ORDER:
        inv, dat, sel = d[(wl, "inv")], d[(wl, "data")], d[(wl, "selective")]
        sn_i = float(inv["total_snoops"])
        ft_i = float(inv["h0_device_sent"])
        wr_i = float(inv["h0_write_lat_ns"])
        cells = [
            WL_LABEL[wl], share[wl],
            f"{sn_i/1e3:,.0f}k",
            pct0(dat['total_snoops'], sn_i),
            pct0(sel['total_snoops'], sn_i),
            f"{pct(dat['h0_device_sent'], ft_i):+.1f}\\%",
            f"{pct(sel['h0_device_sent'], ft_i):+.1f}\\%",
            pct0(dat['h0_write_lat_ns'], wr_i),
            pct0(sel['h0_write_lat_ns'], wr_i),
            f"{int(sel['sel_data_granted']):,} / {int(sel['sel_inv_forced']):,}",
        ]
        body.append("    " + " & ".join(cells) + r" \\")
    tex = r"""% Auto-generated by results/scripts/tab7_tab8_bismart.py
% Source: 20260731_bi_paper_package_9596dd0d/data/e10_summary.csv (raw counts/ns).
% Baseline = static BISnpInv; percentages computed from raw CSV values.
\begin{table*}[t]
  \centering
  \small
  \setlength{\tabcolsep}{5pt}
  \caption{Static BISnpData vs.\ \emph{BISmart} (selective BISnpData) on real-workload traces
  (3 hosts, unlimited SF). All Data/Sel.\ percentages are changes relative to
  static BISnpInv; the Inv column gives the absolute snoop count. BISmart
  matches the winning static scheme on every workload; the decision split
  (Data/Inv grants) tracks the sharing structure.}
  \label{tab:bi-workloads}
  \begin{threeparttable}
  \begin{tabular}{@{}l l r rr rr rr c@{}}
    \toprule
    & & \multicolumn{3}{c}{BI snoops} & \multicolumn{2}{c}{Owner fetches (vs.\ Inv)}
      & \multicolumn{2}{c}{Write lat.\ (vs.\ Inv)} & BISmart \\
    \cmidrule(lr){3-5} \cmidrule(lr){6-7} \cmidrule(lr){8-9}
    Workload & Sharing & Inv & Data & Sel.\ & Data & Sel.\ & Data & Sel.\
      & Data\,/\,Inv grants \\
    \midrule
__BODY__
    \bottomrule
  \end{tabular}
  \end{threeparttable}
\end{table*}
"""
    (TABS / "tab_bi_workloads.tex").write_text(tex.replace("__BODY__", "\n".join(body)))


# ===========================================================================
# TABLE — SF-capacity orthogonality (kmeans + ycsb_c, complete rows only)
# ===========================================================================
def tab_sf_sweep():
    d = {}
    for x in rows("e9d_summary.csv"):
        d[(x["workload"], x["sf_capacity_lines"], x["scheme"])] = x
    caps = [("unlimited", "$\\infty$"), ("131072", "128k"), ("65536", "64k")]
    body = []
    for wl in ["kmeans", "ycsb_c"]:
        for j, (cap, lab) in enumerate(caps):
            if (wl, cap, "inv") not in d:
                continue
            i, a = d[(wl, cap, "inv")], d[(wl, cap, "data")]
            fetch_delta = pct(a["h0_device_sent"], i["h0_device_sent"])
            cells = [
                WL_LABEL[wl] if j == 0 else "",
                lab,
                f"{float(i['total_snoops'])/1e3:,.0f}k",
                f"{float(a['total_snoops'])/1e3:,.0f}k",
                f"{int(i['evict_bisnp']):,}",
                f"{int(a['evict_bisnp']):,}",
                f"{fetch_delta:+.1f}\\%",
            ]
            body.append("    " + " & ".join(cells) + r" \\")
        if wl == "kmeans":
            body.append(r"    \midrule")
    tex = r"""% Auto-generated by results/scripts/tab7_tab8_bismart.py
% Source: 20260731_bi_paper_package_9596dd0d/data/e9d_summary.csv.
\begin{table}[t]
  \centering
  \small
  \setlength{\tabcolsep}{4pt}
  \caption{SF capacity is orthogonal to the snoop-type choice: capacity-eviction
  BISnp counts are scheme-neutral (Inv vs.\ Data within $\pm0.01\%$), and the
  kmeans fetch saving persists at every capacity.}
  \label{tab:bi-sf-sweep}
  \begin{tabular}{@{}l c rr rr r@{}}
    \toprule
    & SF & \multicolumn{2}{c}{Total snoops} & \multicolumn{2}{c}{Evict.\ BISnp}
      & Fetches \\
    \cmidrule(lr){3-4} \cmidrule(lr){5-6}
    Workload & cap.\ & Inv & Data & Inv & Data & Data vs.\ Inv \\
    \midrule
__BODY__
    \bottomrule
  \end{tabular}
\end{table}
"""
    (TABS / "tab_bi_sf_sweep.tex").write_text(tex.replace("__BODY__", "\n".join(body)))


def main():
    fig_e8a()
    fig_e9b_calibration()
    fig_e9b_damage()
    fig_e10()
    tab_workloads()
    tab_sf_sweep()
    for p in sorted(FIGS.glob("*.pdf")) + sorted(TABS.glob("*.tex")):
        print("  ", p.relative_to(OUT.parent))


if __name__ == "__main__":
    main()
