#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Compare a re-run data CSV with the authors' CSV.

  python3 compare_data.py REFERENCE.csv RERUN.csv [--rtol 0.0] [--key col,col] [--ignore col,col]

Rows are aligned on --key (default: row order). For every shared numeric column it prints the max
absolute and relative difference; a column passes when every |a-b| <= rtol*|a| + 1e-9.
Deterministic simulator outputs use --rtol 0 (bit-identical); wall-clock columns are ignored or given a
tolerance. Exit code 1 if any column fails or rows/columns are missing.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("shipped"); ap.add_argument("rerun")
    ap.add_argument("--rtol", type=float, default=0.0)
    ap.add_argument("--key", default="")
    ap.add_argument("--ignore", default="")
    a = ap.parse_args()
    s, r = pd.read_csv(a.shipped), pd.read_csv(a.rerun)
    ign = {c for c in a.ignore.split(",") if c}
    if a.key:
        k = a.key.split(",")
        s, r = s.set_index(k).sort_index(), r.set_index(k).sort_index()
        missing = s.index.difference(r.index)
        if len(missing):
            print(f"FAIL: {len(missing)} rows missing in rerun, e.g. {list(missing[:3])}"); return 1
        r = r.loc[s.index]
    elif len(s) != len(r):
        print(f"FAIL: row count {len(s)} vs {len(r)}"); return 1
    bad = 0
    for c in s.columns:
        if c in ign:
            continue
        if c not in r.columns:
            print(f"{c:<32} MISSING in rerun"); bad += 1; continue
        x, y = s[c].to_numpy(), r[c].to_numpy()
        if pd.api.types.is_numeric_dtype(s[c]) and pd.api.types.is_numeric_dtype(r[c]):
            x, y = x.astype(float), y.astype(float)
            both = ~(np.isnan(x) & np.isnan(y))
            d = np.abs(x - y)[both]
            rel = (d / np.maximum(np.abs(x[both]), 1e-12)) if d.size else d
            ok = bool(np.all(d <= a.rtol * np.abs(x[both]) + 1e-9)) and not np.any(np.isnan(d))
            print(f"{c:<32} {'OK ' if ok else 'FAIL'} max|d|={d.max() if d.size else 0:.6g} max rel={rel.max() if rel.size else 0:.3%}")
        else:
            ok = bool((pd.Series(x).fillna("").astype(str).values == pd.Series(y).fillna("").astype(str).values).all())
            print(f"{c:<32} {'OK ' if ok else 'FAIL'} (text)")
        bad += not ok
    print("PASS" if not bad else f"FAIL ({bad} columns)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
