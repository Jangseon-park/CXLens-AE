#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Compare regenerated outputs (out/) with the files used in the paper (reference/).

figures : rasterized at 100 dpi (pdftoppm) and compared pixel by pixel -> IDENTICAL / NEAR / DIFF (max, % pixels);
          REDRAWN (not a failure) when this machine draws with another Matplotlib release or serif font than the authors
values  : *_values.csv compared numerically (rtol 1e-6)                -> MATCH / MISMATCH
tables  : numbers inside the tabular body compared in order, after removing paper-only markup
          (\\rev{}, \\revdel{}, \\trimdel{}, comments)                   -> MATCH / MISMATCH
Writes out/compare_report.csv and prints a summary. Exit code 1 on any DIFF/MISMATCH/MISSING.
"""
from __future__ import annotations

import csv
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EXP, OUT = ROOT / "reference", ROOT / "out"

FIGS = [  # (paper item, expected file, regenerated file)
    ("Fig 1a", "fig1_simulator_comparison_a.pdf", "fig1_simulator_comparison_a.pdf"),
    ("Fig 1b", "fig1_simulator_comparison_b.pdf", "fig1_simulator_comparison_b.pdf"),
    ("Fig 5", "fig5_ddr5_jedec.pdf", "fig5_ddr5_jedec.pdf"),
    ("Fig 6", "fig_val_loadlat_combined.pdf", "fig6_load_latency.pdf"),
    ("Fig 7", "fig_val_multihost_bw.pdf", "fig7_multi_host.pdf"),
    ("Fig 8", "fig8_switch.pdf", "fig8_switch.pdf"),
    ("Fig 9", "fig9_ablation_scalability.pdf", "fig9_ablation_scalability.pdf"),
    ("Fig 10", "fig10_back_invalidation.pdf", "fig10_back_invalidation.pdf"),
]
VALUES = [  # (paper item, values csv)
    ("Fig 5", "fig5_ddr5_jedec_values.csv"),
    ("Fig 6", "fig6_load_latency_values.csv"),
    ("Fig 6 (k,l)", "fig6_load_latency_breakdown_values.csv"),
    ("Fig 7", "fig7_multi_host_values.csv"),
    ("Fig 8", "fig8_switch_values.csv"),
    ("Fig 9 (a,b)", "fig9ab_shared_queue_values.csv"),
    ("Fig 9 (c)", "fig9c_simple_dram_values.csv"),
    ("Fig 9 (d,e)", "fig9de_scalability_values.csv"),
    ("Table IV", "tab_policy_packing_values.csv"),
    ("Table VI", "tab_app_values.csv"),
]
TABLES = [  # (paper item, expected tex, regenerated tex)
    ("Table IV", "tab_policy_packing.tex", "tab_policy_packing.tex"),
    ("Table V", "tab_flit_master.tex", "tab_flit_master.tex"),
    ("Table VI", "tab_app.tex", "tab_app.tex"),
    ("Table VII", "tab_bi_workloads.tex", "gen_bi/tables/tab_bi_workloads.tex"),
    ("Table VIII", "tab_bi_sf_sweep.tex", "gen_bi/tables/tab_bi_sf_sweep.tex"),
]


_only = os.environ.get("COMPARE_ONLY")          # plot.py of one experiment: compare only its items
if _only:
    _keep = set(_only.split(";"))
    FIGS = [x for x in FIGS if x[0] in _keep]
    VALUES = [x for x in VALUES if x[0] in _keep]
    TABLES = [x for x in TABLES if x[0] in _keep]


def raster(pdf: Path, tmp: Path) -> np.ndarray:
    stem = tmp / pdf.stem
    subprocess.run(["pdftoppm", "-r", "100", "-gray", "-singlefile", str(pdf), str(stem)], check=True)
    data = (stem.with_suffix(".pgm")).read_bytes()
    parts = data.split(maxsplit=4)
    w, h = int(parts[1]), int(parts[2])
    return np.frombuffer(parts[4][-w * h:], dtype=np.uint8).reshape(h, w)


def strip_markup(tex: str) -> str:
    tex = "\n".join(re.sub(r"(?<!\\)%.*", "", l) for l in tex.splitlines())   # comments, not \%
    for macro in ("revdel", "trimdel", "delc", "del", "aedel"):          # deleted text: drop with its argument
        tex = re.sub(r"\\" + macro + r"\{(?:[^{}]|\{[^{}]*\})*\}", "", tex)
    tex = re.sub(r"\\(rev|add|trim|aenew)\{", "{", tex)              # inserted text: keep the argument
    return tex


def table_numbers(tex: str) -> list[str]:
    tex = strip_markup(tex)
    m = re.search(r"\\begin\{tabular\*?\}.*?\\end\{tabular\*?\}", tex, re.S)
    body = m.group(0) if m else tex
    body = re.sub(r"\\(toprule|midrule|bottomrule|cmidrule)(\([^)]*\))?(\{[^}]*\})?", "", body)
    body = re.sub(r"\\begin\{tabular\*?\}(\{[^}]*\})+", "", body)
    body = body.replace("{,}", "")
    # \multicolumn header cells are layout, not results (the paper copy trims one header row)
    body = re.sub(r"\\multicolumn\{\d+\}\{[^}]*\}\{(?:[^{}]|\{[^{}]*\})*\}", "", body)
    body = re.sub(r"\\tnote\{[^}]*\}", "", body)
    return re.findall(r"[-+]?\d+(?:\.\d+)?", body)


AUTHORS_RENDERING = ("3.10", "Times New Roman")     # Matplotlib release and serif font of the paper's figures


def rendering() -> tuple[str, str]:
    """Matplotlib release and the serif font the plot scripts get on this machine."""
    import matplotlib
    from matplotlib import font_manager as fm
    font = fm.findfont(fm.FontProperties(family=["Times New Roman", "Times", "DejaVu Serif"]))
    return ".".join(matplotlib.__version__.split(".")[:2]), fm.FontProperties(fname=font).get_name()


def main() -> int:
    rows, bad = [], 0
    here = rendering(); same_rendering = here == AUTHORS_RENDERING
    local = set(filter(None, os.environ.get("COMPARE_LOCAL_ITEMS", "").split(";")))   # items drawn from this machine's measurements
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        for item, e, o in FIGS:
            same = same_rendering and item not in local
            ef, of = EXP / "figures" / e, OUT / o
            if not of.exists():
                rows.append((item, "figure", e, "MISSING", "")); bad += 1; continue
            (tmp / "e").mkdir(exist_ok=True); (tmp / "o").mkdir(exist_ok=True)
            a, b = raster(ef, tmp / "e"), raster(of, tmp / "o")
            if a.shape != b.shape:
                rows.append((item, "figure", e, "DIFF" if same else "REDRAWN", f"size {a.shape} vs {b.shape}")); bad += same; continue
            d = np.abs(a.astype(int) - b.astype(int))
            frac = (d > 16).mean() * 100
            st = "IDENTICAL" if d.max() == 0 else ("NEAR" if frac < 0.05 else ("DIFF" if same else "REDRAWN"))
            bad += st == "DIFF"
            rows.append((item, "figure", e, st, f"max {d.max()}, {frac:.3f}% px > 16"))
    for item, v in VALUES:
        ef, of = EXP / "values" / v, OUT / v
        if not of.exists():
            rows.append((item, "values", v, "MISSING", "")); bad += 1; continue
        a, b = pd.read_csv(ef), pd.read_csv(of)
        ok = a.shape == b.shape and list(a.columns) == list(b.columns)
        note = ""
        if ok:
            for c in a.columns:
                if pd.api.types.is_numeric_dtype(a[c]) and pd.api.types.is_numeric_dtype(b[c]):
                    if not np.allclose(a[c], b[c], rtol=1e-6, atol=1e-9, equal_nan=True):
                        ok, note = False, f"column {c}"; break
                elif not (a[c].fillna("").astype(str) == b[c].fillna("").astype(str)).all():
                    ok, note = False, f"column {c}"; break
        else:
            note = f"shape {a.shape} vs {b.shape}"
        measured = not ok and item in local
        bad += not ok and not measured
        rows.append((item, "values", v, "MATCH" if ok else ("MEASURED" if measured else "MISMATCH"), note))
    for item, e, o in TABLES:
        ef, of = EXP / "tables" / e, OUT / o
        if not of.exists():
            rows.append((item, "table", e, "MISSING", "")); bad += 1; continue
        a, b = table_numbers(ef.read_text()), table_numbers(of.read_text())
        ok = a == b
        note = f"{len(a)} numbers" if ok else f"expected {len(a)} vs regenerated {len(b)} numbers; first diff " + next(
            (f"#{i}: {x} vs {y}" for i, (x, y) in enumerate(zip(a, b)) if x != y), "(length)")
        bad += not ok
        rows.append((item, "table", e, "MATCH" if ok else "MISMATCH", note))
    OUT.mkdir(exist_ok=True)
    with open(OUT / "compare_report.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["item", "kind", "file", "status", "note"]); w.writerows(rows)
    for r in rows:
        print(f"{r[0]:<12} {r[1]:<7} {r[3]:<10} {r[2]}  {r[4]}")
    print(f"\n{len(rows) - bad}/{len(rows)} OK (NEAR = < 0.05% of pixels differ, e.g. font hinting)")
    if any(r[3] in ("REDRAWN", "MEASURED") and r[0] in local for r in rows):
        print("REDRAWN / MEASURED = drawn from results of this machine (wall time, or a build with another C++ standard library),\n"
              "which are not expected to equal the authors\'. Compare the figure with the one in experiments/reference/figures/ by eye.")
    elif any(r[3] == "REDRAWN" for r in rows):
        print(f"REDRAWN = drawn here with Matplotlib {here[0]} and the font {here[1]}; the paper's figures use Matplotlib "
              f"{AUTHORS_RENDERING[0]} and {AUTHORS_RENDERING[1]},\nso their pixels cannot be compared. "
              "Compare the new figure with the one in experiments/reference/figures/ by eye.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
