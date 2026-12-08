#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""fig9_timing_compare.py cost|scale REF.csv NEW.csv: verdict for the wall-clock experiments of Fig. 9 (c) and (d),(e).

Wall time depends on the machine, so two things are checked: the number of simulation events of every configuration
equals the authors' (the simulation itself is deterministic), and the relative result agrees within 10%:
  cost   speed-up of the simple DRAM model (V2a) over the bank-level model (V0) as drawn in the figure
  scale  simulation speed with one host and one device divided by the speed with 64 hosts and 64 devices
Prints one verdict (PASS ... / FAIL ...) and exits 1 on FAIL."""
import csv
import statistics as st
import sys
from collections import defaultdict

mode, ref_path, new_path = sys.argv[1:4]
load = lambda p: list(csv.DictReader(open(p, newline="")))
ref, new = load(ref_path), load(new_path)
TOL = 0.10


def by(rows, keys, value):
    d = defaultdict(list)
    for r in rows:
        if r.get(value) not in (None, "", "nan"):
            d[tuple(r[k] for k in keys)].append(float(r[value]))
    return d


if mode == "cost":
    keys, name = ("variant", "device", "read_ratio"), "speed-up of the simple DRAM model"

    def result(rows):   # as drawn in Fig. 9 (c): second device, read ratios 0.1-0.9, mean of (median V0 / median V2a)
        wall = {k: st.median(v) for k, v in by(rows, keys, "wall_s").items()}
        ratios = [wall[("V0", d, r)] / wall[("V2a", d, r)] for (v, d, r) in wall
                  if v == "V0" and d in ("cxlb", "cxlb") and 0.1 <= float(r) <= 0.9 and ("V2a", d, r) in wall]
        return st.mean(ratios) if ratios else float("nan")
else:
    keys, name = ("sweep", "N", "M", "S"), "speed at 1x1 over speed at 64x64"

    def result(rows):
        speed = {k: st.median(v) for k, v in by(rows, keys, "req_per_s").items()}
        one = [v for k, v in speed.items() if k[1:] == ("1", "1", "1")]; big = [v for k, v in speed.items() if k[1:3] == ("64", "64")]
        return st.mean(one) / st.mean(big) if one and big else float("nan")

ev_ref = {k: set(v) for k, v in by(ref, keys, "events").items()}
ev_new = {k: set(v) for k, v in by(new, keys, "events").items()}
same = sum(1 for k, v in ev_new.items() if v == ev_ref.get(k))
a, b = result(new), result(ref)
ok_events = bool(ev_new) and same == len(ev_new)
ok_ratio = a == a and abs(a / b - 1) <= TOL
text = f"events identical in {same} of {len(ev_new)} configurations; {name} {a:.2f}x, authors' {b:.2f}x"
print(("PASS (" if ok_events and ok_ratio else "FAIL (") + text + ("" if ok_ratio or a != a else f": more than {TOL:.0%} apart") + ")")
sys.exit(0 if ok_events and ok_ratio else 1)
