#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Parse run.logs into CSVs.  usage: extract_summary.py <OUT>
  OUT/ratio/<vendor>_<variant>_<on|off>[_4ch]/r<r>/run.log -> OUT/ratio_sweep.csv (+ _4ch)
  OUT/window/<V0c1000|CMp2000>_N<N>/r<r>/run.log            -> OUT/window_sweep.csv
Units: BW GiB/s (sim meter is decimal GB/s -> / 1.0737); latency = raw e2e (issue -> completion incl. RC), ns.
Payload efficiency = data bytes / wire bytes per flit: M2S avg_RWD*64/256, S2M avg_DRS*64/256.
Link utilization = flits*256 B / sim time / 31.4 GB/s (Gen5 x8 raw).  Identity: BW_dir(GB/s) = util * 31.4 * payload."""
import csv, os, re, sys
OUT = sys.argv[1]; U = 1.0737; LINK = 31.4e9
RX = {"rbw": r"Read  - Average bandwidth:\s*([\d.]+)GiB", "wbw": r"Write - Average bandwidth:\s*([\d.]+)GiB",
      "rl": r"Read  - Raw e2e lat \(ns[^=]*=([\d.]+)", "wl": r"Write - Raw e2e lat \(ns[^=]*=([\d.]+)",
      "ticks": r"Total Ticks: (\d+)",
      "m2s": r"\[M2S-PACK FINAL\] total_packs=(\d+) avg_REQ=([\d.]+) avg_RWD=([\d.]+) avg_slots=([\d.]+)/15 REQ_only=(\d+)",
      "s2m": r"\[S2M-PACK FINAL\] total_packs=(\d+) avg_DRS=([\d.]+) avg_NDR=([\d.]+) avg_slots=([\d.]+)/15 DRS_only=(\d+) NDR_only=(\d+)",
      "dbr": r"\[DownMemBus READ\][^\n]*outport_full=(\d+)", "dbw": r"\[DownMemBus WRITE\][^\n]*outport_full=(\d+)",
      "hd_r": r"Time Breakdown — Read.*?CXL Ctrl Host Down: ([\d.]+) ns", "hd_w": r"Time Breakdown — Write.*?CXL Ctrl Host Down: ([\d.]+) ns"}
def parse(log):
    s = open(log, errors="ignore").read(); g = lambda k: re.search(RX[k], s)
    d = {}
    for k in ("rbw", "wbw"): d[k] = float(g(k).group(1)) / U
    for k in ("rl", "wl"): d[k] = float(g(k).group(1))
    t = int(g("ticks").group(1)) * 1e-12
    m, q = g("m2s"), g("s2m")
    d["m2s_flits"], d["m2s_req"], d["m2s_rwd"], d["m2s_slots"], d["m2s_req_only"] = int(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), int(m.group(5))
    d["s2m_flits"], d["s2m_drs"], d["s2m_ndr"], d["s2m_slots"] = int(q.group(1)), float(q.group(2)), float(q.group(3)), float(q.group(4))
    d["m2s_payload"] = d["m2s_rwd"] * 64 / 256 * 100; d["s2m_payload"] = d["s2m_drs"] * 64 / 256 * 100
    d["m2s_util"] = d["m2s_flits"] * 256 / t / LINK * 100; d["s2m_util"] = d["s2m_flits"] * 256 / t / LINK * 100
    d["write_bw_pred"] = d["m2s_util"] / 100 * LINK * d["m2s_payload"] / 100 / 1e9 / U   # GiB/s
    d["read_bw_pred"] = d["s2m_util"] / 100 * LINK * d["s2m_payload"] / 100 / 1e9 / U
    for k in ("dbr", "dbw"): d[k] = int(g(k).group(1)) if g(k) else 0
    for k in ("hd_r", "hd_w"):
        m2 = re.search(RX[k], s, re.S); d[k] = float(m2.group(1)) if m2 else 0.0
    return d
COLS = ["read_bw", "write_bw", "total_bw", "read_lat", "write_lat", "m2s_payload", "s2m_payload", "m2s_util", "s2m_util",
        "write_bw_pred", "read_bw_pred", "m2s_slots", "s2m_slots", "m2s_flits", "s2m_flits", "m2s_req_only", "dimm_read_port_full", "dimm_write_port_full", "host_m2s_queue_wait_read", "host_m2s_queue_wait_write"]
def row(d): return [f"{d['rbw']:.3f}", f"{d['wbw']:.3f}", f"{d['rbw']+d['wbw']:.3f}", f"{d['rl']:.1f}", f"{d['wl']:.1f}", f"{d['m2s_payload']:.2f}", f"{d['s2m_payload']:.2f}",
                    f"{d['m2s_util']:.2f}", f"{d['s2m_util']:.2f}", f"{d['write_bw_pred']:.3f}", f"{d['read_bw_pred']:.3f}", f"{d['m2s_slots']:.2f}", f"{d['s2m_slots']:.2f}",
                    d["m2s_flits"], d["s2m_flits"], d["m2s_req_only"], d["dbr"], d["dbw"], f"{d['hd_r']:.1f}", f"{d['hd_w']:.1f}"]
for tag, suffix in (("1ch", ""), ("4ch", "_4ch")):
    rows = []
    for vend, p in (("cxl_b", "cxlb"), ("cxl_a", "cxla")):
        for v in ("V0", "merged"):
            for o in ("on", "off"):
                for r in [f"{i/10:.1f}" for i in range(1, 10)]:
                    log = os.path.join(OUT, "ratio", f"{p}_{v}_{o}{suffix}", f"r{r}", "run.log")
                    if os.path.exists(log): rows.append([vend, f"{v}_{o}", r] + row(parse(log)))
    if rows:
        with open(os.path.join(OUT, f"ratio_sweep{suffix}.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["vendor", "variant", "r"] + COLS); w.writerows(rows)
        print(f"ratio_sweep{suffix}.csv: {len(rows)} rows")
for suffix in ("", "_4ch"):
    rows = []
    for v in ("V0c1000", "CMp2000"):
        for N in (240, 400, 600, 800, 1200):
            for r in ("0.3", "0.5", "0.7"):
                log = os.path.join(OUT, "window" + suffix, f"{v}_N{N}", f"r{r}", "run.log")
                if os.path.exists(log): rows.append([v, r, N] + row(parse(log)))
    if rows:
        with open(os.path.join(OUT, f"window_sweep{suffix}.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["variant", "r", "N"] + COLS); w.writerows(rows)
        print(f"window_sweep{suffix}.csv: {len(rows)} rows")
