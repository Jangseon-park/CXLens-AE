#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Figure 6 (k), (l): read latency breakdown with the load model of the thread sweep (read mode, 1, 10 and 20 threads)
for four flit/packing configurations per device. Only three configuration keys differ from the Fig. 6 configuration.
  K1 68B MDH on | K2 68B MDH off | K3 256B rollover on (= the Fig. 6 configuration, reproduction check) | K4 256B rollover off
usage: breakdown_run.py <out_dir> [--bin BIN] [--jobs 6] [--threads 1,10,20] [--n 60000]
-> <out_dir>/runs/<device>/<K>/t<tt>/run.log, <out_dir>/f8_breakdown.csv, <out_dir>/k3_reproduction.csv"""
import argparse, csv, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[2]; R11 = REPO / "../fig6_load-latency/inputs/fig6_load_latency"
sys.path.insert(0, str(REPO.parent / "common" / "tracegen")); import sweep_bw_lat as sb  # noqa: E402
LOAD = {"cxl_b": dict(k=40, nmax=800, kw=150, nwmax=290), "cxl_a": dict(k=40, nmax=800, kw=120, nwmax=265)}
CFG = {"cxl_b": R11 / "configs/cfg_cxlb_V0.yaml", "cxl_a": R11 / "configs/cfg_cxla_V0.yaml"}
KNOBS = {"K1": dict(flit="68B", mdh=True, rollover=None), "K2": dict(flit="68B", mdh=False, rollover=None),
         "K3": dict(flit=None, mdh=None, rollover=None), "K4": dict(flit=None, mdh=None, rollover=False)}
CATS = ["Host Residual", "Network Link", "CXL Ctrl Host Down", "CXL Ctrl Host Up", "Switch Stay", "CXL Ctrl Dev Down", "CXL Ctrl Dev Up", "Memory Queue", "Memory Access", "Total"]
RX_RAW = re.compile(r"HostTraceUpwardCtrl:: Read *- Raw e2e lat \(ns, issue->completion incl\. RC\): avg=([\d.]+)")
RX_BW = re.compile(r"HostTraceUpwardCtrl:: Read *- Average bandwidth: ([\d.]+)GiB/s")

def knob_cfg(txt, K):
    """Apply the K knobs to every cxl_ctrl_config_template_* block (the 4 templates); K3 returns the text unchanged."""
    kn = KNOBS[K]
    if kn["flit"] is not None:
        txt = re.sub(r'^    flit_mode: "[0-9]+B"\n', "", txt, flags=re.M); txt = re.sub(r"^    mdh_enabled: (true|false)\n", "", txt, flags=re.M)
        txt = re.sub(r'^(    ctrl_type: "cxl3\.0")\n', lambda m: f'{m.group(1)}\n    flit_mode: "{kn["flit"]}"\n    mdh_enabled: {"true" if kn["mdh"] else "false"}\n', txt, flags=re.M)
    if kn["rollover"] is not None:
        txt = re.sub(r"^(      rollover_enabled: )(true|false)", lambda m: m.group(1) + ("true" if kn["rollover"] else "false"), txt, flags=re.M)
    return txt

def load_cfg(txt, n_mlp, n_w):   # identical to thread_sweep.py
    txt = re.sub(r"^(  host_mlp_reads: )\d+", rf"\g<1>{n_mlp}", txt, flags=re.M); txt = re.sub(r"^  host_mlp_writes: \d+.*\n", "", txt, flags=re.M)
    if n_w > 0: txt = re.sub(r"^(  host_mlp_reads: .*)$", rf"\1\n  host_mlp_writes: {n_w}", txt, flags=re.M)
    return txt

def parse(log):
    d = {}; blk = log.split("=== Time Breakdown — Read")[1].split("\n\n")[0] if "=== Time Breakdown — Read" in log else ""
    for c in CATS:
        m = re.search(rf"^  {re.escape(c)}: ([\d.]+) ns", blk, re.M); d[c] = float(m.group(1)) if m else None
    m = RX_RAW.search(log); d["e2e_lat_ns"] = float(m.group(1)) if m else None
    m = RX_BW.search(log); d["bw_meter"] = float(m.group(1)) if m else None
    m = re.search(r"\[S2M-PACK FINAL\] total_packs=(\d+) avg_DRS=([\d.]+) avg_NDR=([\d.]+) avg_slots=([\d.]+)/(\d+)", log); d["s2m_packs"], d["s2m_avg_DRS"], d["s2m_avg_slots"], d["s2m_slot_cap"] = (int(m.group(1)), float(m.group(2)), float(m.group(4)), int(m.group(5))) if m else (None,) * 4
    m = re.search(r"Total Ticks: (\d+)", log); d["total_ticks_ps"] = int(m.group(1)) if m else None
    m = re.search(r"sum\(all categories\) / e2e = ([\d.]+)\s+\(violating flits: ([\d.]+)%\)", log); d["invariant"], d["violating_pct"] = (float(m.group(1)), float(m.group(2))) if m else (None, None)
    m = re.search(r"HostTraceDownwardModule: sent=(\d+) pending_read=(\d+) pending_write=(\d+)", log); d["sent"], d["pending"] = (int(m.group(1)), int(m.group(2)) + int(m.group(3))) if m else (None, None)
    m = re.search(r"Total Instructions: (\d+)", log); d["instructions"] = int(m.group(1)) if m else None
    m = re.search(r"Recv count: (\d+)", log); d["recv_ch0"] = int(m.group(1)) if m else None
    d["recv_total"] = sum(int(x) for x in re.findall(r"Recv count: (\d+)", log)); return d

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out", type=Path); ap.add_argument("--bin", default=str(REPO / "build/stand-alone/build_rebuttal/CXL_Universal/bin/CXL_Universal"))
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--threads", default="1,10,20"); ap.add_argument("--n", type=int, default=60000)
    ap.add_argument("--r11-results", type=Path, default=R11 / "results", help="load-latency results to check K3 against (<dir>/<vendor>/runs/read/tXX/run.log)"); a = ap.parse_args()
    threads = [int(x) for x in a.threads.split(",")]; jobs = []
    for v in ("cxl_b", "cxl_a"):
        base = CFG[v].read_text(); req = sb.parse_transfer_size(CFG[v]); L = LOAD[v]
        for K in KNOBS:
            ktxt = knob_cfg(base, K); (HERE.parent / "configs").mkdir(exist_ok=True); (HERE.parent / "configs" / f"cfg_{v}_{K}.yaml").write_text(ktxt)
            for t in threads:
                n_mlp = L["k"] if t == 1 else min(L["k"] * (t - 1), L["nmax"]); n_w = L["kw"] if t == 1 else min(L["kw"] * (t - 1), L["nwmax"])
                offered = 1.0 if t == 1 else 100.0
                rd = a.out / "runs" / v / K / f"t{t:02d}"; rd.mkdir(parents=True, exist_ok=True)
                cfg = rd / "config.yaml"; cfg.write_text(load_cfg(ktxt, n_mlp, n_w))
                tr = a.out / "traces" / v / f"read_t{t:02d}.trace"
                if not tr.exists(): sb.gen_trace(tr, a.n, sb.interval_ps(offered, req), 256 * 1024 * 1024, 0xC0FFEE, "read", req)
                jobs.append((v, K, t, n_mlp, n_w, offered, cfg, tr, rd))
    def run(j):
        v, K, t, n_mlp, n_w, offered, cfg, tr, rd = j
        if not (rd / "run.log").exists() or "Total Ticks" not in (rd / "run.log").read_text(errors="ignore"): sb.run_sim(a.bin, str(cfg.resolve()), str(tr.resolve()), rd)
        d = parse((rd / "run.log").read_text(errors="ignore")); print(f"{v} {K} t={t}: bw={d['bw_meter']} e2e={d['e2e_lat_ns']} DevUp={d['CXL Ctrl Dev Up']} DRS={d['s2m_avg_DRS']} slots={d['s2m_avg_slots']}", flush=True)
        return (v, K, t, n_mlp, n_w, offered, d)
    with ThreadPoolExecutor(a.jobs) as ex: res = list(ex.map(run, jobs))
    kdesc = {"K1": ("68B", "mdh_enabled=true"), "K2": ("68B", "mdh_enabled=false"), "K3": ("256B", "rollover_enabled=true (= R11)"), "K4": ("256B", "rollover_enabled=false")}
    cols = ["device", "config", "flit", "knob", "threads", "host_mlp_reads", "host_mlp_writes", "offered_gib", "bw_meter_gbps", "bw_gib", "e2e_lat_ns"] + CATS + ["s2m_avg_DRS", "s2m_avg_slots", "s2m_slot_cap", "s2m_packs", "invariant", "violating_pct", "total_ticks_ps", "requests", "sent", "pending", "recv_total"]
    with open(a.out / "f8_breakdown.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for v, K, t, n_mlp, n_w, offered, d in sorted(res, key=lambda r: (r[0] != "cxl_b", r[1], r[2])):
            w.writerow([v, K, kdesc[K][0], kdesc[K][1], t, n_mlp, n_w, offered, d["bw_meter"], round(d["bw_meter"] / 1.0737, 3) if d["bw_meter"] else None, d["e2e_lat_ns"]] + [d[c] for c in CATS] + [d["s2m_avg_DRS"], d["s2m_avg_slots"], d["s2m_slot_cap"], d["s2m_packs"], d["invariant"], d["violating_pct"], d["total_ticks_ps"], d["instructions"], d["sent"], d["pending"], d["recv_total"]])
    # K3 reproduction vs the load-latency runs <r11-results>/<vendor>/runs/read/tXX/run.log (field-by-field exact)
    if not (a.r11_results / "cxl_b/runs/read").is_dir(): print(f"K3 reproduction skipped: no load-latency runs in {a.r11_results}"); return
    with open(a.out / "k3_reproduction.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["device", "threads", "field", "f8_K3", "r11", "equal"]); bad = 0
        for v, K, t, *_, d in res:
            if K != "K3": continue
            r = parse((a.r11_results / v / "runs/read" / f"t{t:02d}" / "run.log").read_text(errors="ignore"))
            for k in ["bw_meter", "e2e_lat_ns"] + CATS + ["s2m_avg_DRS", "s2m_avg_slots", "s2m_packs", "total_ticks_ps", "invariant", "violating_pct", "instructions", "recv_total"]:
                eq = int(d[k] == r[k]); bad += 1 - eq; w.writerow([v, t, k, d[k], r[k], eq])
        print(f"K3 reproduction: {bad} differing fields (0 = exact)")
if __name__ == "__main__": main()
