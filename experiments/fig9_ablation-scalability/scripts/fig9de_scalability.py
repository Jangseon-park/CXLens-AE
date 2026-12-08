#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 9 (d), (e): simulation speed against system size. Column width, two panels.

Both panels come from the same runs: one pinned core, statistics collection off, 4M simulated requests in every
configuration, median of 3 runs.
(d) simulated requests per wall-clock second (K) vs hosts + devices (log2), one line per scaling axis: hosts only
    (N hosts -> 1 device), devices only (1 host -> M devices), hosts = devices (N x N, one switch, up to 64 x 64), and
    a two-level switch.
(e) wall-clock time per simulated request (us), stacked by event-processing step; the shares come from
    `perf record -e cycles`.
Data: reference/data/fig9de_scalability/{x2f_scale,x2f_profile}.csv. Usage: python3 fig9de_scalability.py [output_dir]"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "plotting"))
from cxlens_style import COL_W, apply_print_style  # noqa: E402

apply_print_style()

ROOT = Path(__file__).resolve().parents[2] / "reference"
X2F_SCALE = ROOT / "data" / "fig9de_scalability" / "x2f_scale.csv"
X2F_PROF = ROOT / "data" / "fig9de_scalability" / "x2f_profile.csv"
DEFAULT_OUT = ROOT / "figs"

SERIES = [(("Aeq", "Afair"), "Hosts only", "#D55E00", "s"),      # Aeq = the 1x1 base point
          (("Aeq", "B", "Eq"), "Devices only", "#009E73", "^"),  # Eq = 1 host x 16 devices
          (("Aeq", "C", "F"), "N\u00d7N", "#0072B2", "o"),
          (("E",), "2-level sw.", "#CC79A7", "D")]

# (b) profile categories -> stacked groups (bottom to top): simulation engine (blues) below, hardware models above
# Steps every event goes through: (1) popped from the central queue, (2) handed to its component,
# (3) that component's model code runs, (4) follow-up events pushed. Bars split the cost by step.
GROUPS = [("Scheduling", "#0072B2", ["Scheduler"]),                       # (1)+(4) queue pop/push, task invocation
          ("Message passing", "#56B4E9", ["Basic module / clock", "Allocation",  # (2) module pipeline,
                                          "libc++ / std (map, vector, string)"]),  # clock, message alloc.
          ("CXL model", "#D55E00", ["CXL ctrl / packer", "Switch / network"]),   # (3) CXL events only
          ("DRAM model", "#009E73", ["DRAM model"]),                              # (3) DRAM events only
          ("Other", "#BBBBBB", ["Host / trace", "OS / libc", "Other", "Statistics"])]
REQUESTS_B = 4_000_000   # every (b) configuration simulates 4M requests in total
CONFIGS = [("P1", "1×1"), ("P2", "16×1"), ("P3", "1×16"), ("P4", "16×16"), ("P5", "64×64")]


def draw(fig, ax, axb, tags=("a", "b")):
    """Draw (a) and (b) into the given axes (legends inside the panels); returns the values rows."""
    x2 = pd.read_csv(X2F_SCALE)
    x2 = x2[x2.load == "sat"].groupby(["sweep", "N", "M", "S"], as_index=False).median(numeric_only=True)
    x2["endpoints"] = x2.N + x2.M      # hosts + devices (switch count is fixed per series)
    x2["kreq_per_s"] = x2.requests / x2.loop_s / 1e3     # simulated requests per wall-clock second

    prof = pd.read_csv(X2F_PROF)
    assert (prof.stats_collection.astype(str).str.lower() == "false").all()
    ns = prof.groupby(["config", "category"]).self_ns_per_event.mean().unstack(0)
    total = prof.groupby("config").ns_per_event_total.first()    # = unsampled loop-wall median / events
    # per-request wall-clock: (ns per event) x (events per request); every configuration runs 4M requests
    ev_per_req = prof.groupby("config").events.first() / REQUESTS_B
    us_req = ns.mul(ev_per_req, axis=1) / 1e3
    # any category not in GROUPS falls into "Other" so the stack always sums to the profiled total
    known = {c for _, _, cs in GROUPS for c in cs}
    extra = [c for c in ns.index if c not in known]

    # (a)
    rows = []
    for sweeps, label, c, m in SERIES:
        g = x2[x2.sweep.isin(sweeps)].sort_values("endpoints")
        ax.plot(g.endpoints, g.kreq_per_s, color=c, marker=m, markersize=3.6, linewidth=1.2,
                markerfacecolor="white", markeredgewidth=0.9, label=label, zorder=3)
        rows += [dict(panel="a", series=label, N=r.N, M=r.M, S=r.S, endpoints=r.endpoints,
                      kreq_per_s=round(r.kreq_per_s, 2), events_per_s_M=round(r.events_per_s / 1e6, 3))
                 for r in g.itertuples()]
    ax.set_xscale("log", base=2)
    ax.set_xticks([2, 8, 32, 128], ["2", "8", "32", "128"])
    ax.set_ylim(0, 45)
    ax.set_yticks([0, 10, 20, 30, 40])
    ax.set_ylabel("Simulated req./s (K)", labelpad=1)
    ax.set_xlabel(f"Hosts + devices\n({tags[0]}) How it slows down")
    ax.grid(True)

    # (b)
    x = range(len(CONFIGS))
    bottom = [0.0] * len(CONFIGS)
    for name, c, cats in GROUPS:
        cats = cats + (extra if name == "Other" else [])
        v = [float(us_req.loc[[k for k in cats if k in us_req.index], p].sum()) for p, _ in CONFIGS]
        if name == "Other":
            # samples the profiler could not attribute (perf: 3.4-5.1 %, mostly the event loop inlined in main) go to Other,
            # so every bar sums exactly to the measured wall-clock per request
            model_cats = [k for gname, _c, cs in GROUPS if gname != "Other" for k in cs if k in us_req.index]
            stack_wo_other = [float(us_req.loc[model_cats, p].sum()) for p, _ in CONFIGS]
            v = [total[p] * ev_per_req[p] / 1e3 - so for (p, _), so in zip(CONFIGS, stack_wo_other)]
        axb.bar(x, v, 0.72, bottom=bottom, color=c, edgecolor="white", linewidth=0.4, label=name, zorder=2)
        for (p, _), val in zip(CONFIGS, v):
            rows.append(dict(panel="b", config=p, group=name, us_per_request=round(val, 3)))
        bottom = [b + vv for b, vv in zip(bottom, v)]
    for i, (p, _) in enumerate(CONFIGS):
        rows.append(dict(panel="b", config=p, group="TOTAL", us_per_request=round(total[p] * ev_per_req[p] / 1e3, 3),
                         ns_per_event=round(total[p], 2), events_per_request=round(ev_per_req[p], 2),
                         kreq_per_s=round(1e6 / (total[p] * ev_per_req[p]), 2)))
    axb.set_xticks(list(x), [lab for _, lab in CONFIGS], fontsize=7)
    axb.set_ylim(0, 110)      # headroom for the in-panel legend above all bars
    axb.set_yticks([0, 20, 40, 60, 80])
    axb.set_ylabel("Wall-clock / req. (\u00b5s)", labelpad=1)
    axb.set_xlabel(f"Hosts × devices\n({tags[1]}) Why it slows down")
    axb.grid(True, axis="y")

    h_a = [Line2D([0], [0], color=c, marker=m, markersize=3.6, linewidth=1.2, markerfacecolor="white",
                  markeredgewidth=0.9, label=label) for _, label, c, m in SERIES]
    h_b = [Patch(facecolor=c, edgecolor="white", label=name) for name, c, _ in GROUPS]
    # legends inside the empty corners of each panel (no space above the axes)
    ax.legend(handles=h_a, loc="lower left", fontsize=6.3, ncol=2, labelspacing=0.2, columnspacing=0.5,
              handletextpad=0.25, handlelength=1.2, borderaxespad=0.1)
    axb.legend(handles=h_b, loc="upper left", fontsize=6.3, ncol=2,
               labelspacing=0.2, columnspacing=0.6, handletextpad=0.25, handlelength=0.9, borderaxespad=0.15)

    return rows


def main() -> None:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(COL_W, 1.45))
    gs = fig.add_gridspec(1, 2, wspace=0.40, width_ratios=[0.86, 1.14], left=0.115, right=0.99, top=0.97, bottom=0.33)
    ax, axb = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    rows = draw(fig, ax, axb)

    out = out_dir / "fig9de_scalability.pdf"
    fig.savefig(out, bbox_inches=None)
    pd.DataFrame(rows).to_csv(out_dir / "fig9de_scalability_values.csv", index=False)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
