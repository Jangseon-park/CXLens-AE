# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Shared figure style of the CXLens plots (fonts, sizes, colors, PDF settings) and the two line encodings:
measured = dashed line + filled marker, CXLens = solid line + open marker."""
from __future__ import annotations

import matplotlib as mpl

# ---------------------------------------------------------------------------
# Font / rcParams
# ---------------------------------------------------------------------------
# Target: legible when the PDF is scaled to ~\linewidth in acmart sigconf.
BASE_FONT = 24


def apply_style(base_font: int = BASE_FONT) -> None:
    """Apply the CXLens paper figure rcParams (idempotent)."""
    mpl.rcParams.update({
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "font.size":        base_font,
        "axes.labelsize":   base_font,
        "axes.titlesize":   base_font,
        "xtick.labelsize":  base_font - 2,
        "ytick.labelsize":  base_font - 2,
        "legend.fontsize":  base_font - 4,
        "axes.linewidth":   1.0,
        "xtick.major.width": 1.0,
        "ytick.major.width": 1.0,
        "xtick.major.size":  4.0,
        "ytick.major.size":  4.0,
        "lines.linewidth":   2.0,
        "patch.linewidth":   0.8,
        "hatch.linewidth":   0.6,   # thin hatch lines
    })


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
# Address-mapping roles. Column and BG/Bank are merged because our current
# probes cannot distinguish them.
ROLE_MERGE = {
    "Column":  "Col/BG/Bank",
    "BG/Bank": "Col/BG/Bank",
    "Channel": "Channel",
    "Row":     "Row",
}
ROLE_COLOR = {
    "Col/BG/Bank": "#4C9BE8",  # blue
    "Channel":     "#E69F00",  # orange
    "Row":         "#D9605A",  # red
}
ROLE_ORDER = ["Col/BG/Bank", "Channel", "Row"]
ROLE_LABEL = {"Col/BG/Bank": "Col/BG/Bank", "Channel": "Ch", "Row": "Row"}

# Overlay line colors (used by fig07 and future characterization plots).
# Chosen to contrast with role backgrounds (blue / orange / red) and with
# the CXLens teal-green sim bars. Paired with a white stroke halo in-plot.
BW_COLOR  = "#111111"  # near-black
LAT_COLOR = "#C51B7D"  # magenta


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Draw at the size the figure is printed (IEEEtran 10pt conference) and insert
# with width=\columnwidth / \textwidth, no scaling -> every figure prints with
# the same font size. apply_style() above is kept unchanged for older scripts.
COL_W = 3.5    # \columnwidth, inches
TEXT_W = 7.16  # \textwidth, inches

# Okabe-Ito, fixed order; assign by entity, never by rank.
OKABE = ["#0072B2", "#D55E00", "#009E73", "#E69F00", "#CC79A7", "#56B4E9", "#F0E442"]
MEASURED_C = "#000000"   # measured reference when it is not split by series
NEUTRAL_C = "#555555"    # reference lines, annotations


def apply_print_style() -> None:
    """True-size rcParams: labels 8 pt, ticks/legend 7 pt, lines 1.2 pt."""
    apply_style(base_font=8)
    mpl.rcParams.update({
        "xtick.labelsize":   7,
        "ytick.labelsize":   7,
        "legend.fontsize":   7,
        "axes.linewidth":    0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size":  2.5,
        "ytick.major.size":  2.5,
        "xtick.major.pad":   2.0,
        "ytick.major.pad":   2.0,
        "axes.labelpad":     2.0,
        "lines.linewidth":   1.2,
        "lines.markersize":  4.0,
        "patch.linewidth":   0.5,
        "grid.linewidth":    0.4,
        "grid.alpha":        0.4,
        "axes.spines.top":   False,
        "axes.spines.right": False,
        "axes.axisbelow":    True,
        "legend.frameon":    False,
        "legend.handlelength": 1.8,
        "legend.columnspacing": 1.0,
        "savefig.bbox":      "tight",
        "savefig.pad_inches": 0.02,
    })


def plot_measured(ax, x, y, color=MEASURED_C, marker="o", **kw):
    """Measured reference: dashed line, filled markers."""
    return ax.plot(x, y, color=color, linestyle="--", linewidth=1.0, marker=marker,
                   markersize=3.8, markerfacecolor=color, markeredgewidth=0.8, zorder=3, **kw)


def plot_sim(ax, x, y, color, marker="o", **kw):
    """Simulated (CXLens or a variant): solid line, open (white-filled) markers."""
    return ax.plot(x, y, color=color, linewidth=1.2, marker=marker, markersize=4.0,
                   markerfacecolor="white", markeredgewidth=0.9, zorder=4, **kw)
