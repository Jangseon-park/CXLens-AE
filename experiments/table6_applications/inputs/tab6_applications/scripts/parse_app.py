#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""parse_app.py ROOT OUT.csv [PREFIX]: collect the application cells of Table VI into one CSV.

ROOT holds the cell folders <PREFIX>_<cxlb|cxla>_<workload>_t<N>; each has metrics.jsonl (one record per host) and
bw.txt (latency percentiles). One row per (workload, device, threads, host). QPS = 100 / makespan (100 queries per
vector-search trace), tokens/s = 4 / makespan."""
import re, sys, os, json, csv, glob
ROOT = sys.argv[1]   # dir holding {PREFIX}_{policy}_{workload}_t{N} cell dirs
OUT = sys.argv[2]
PREFIX = sys.argv[3] if len(sys.argv) > 3 else "app"
CELL_RE = re.compile(r'^' + re.escape(PREFIX) + r'_([a-z_0-9]+?)_([a-z_0-9]+)_t(\d+)(?:_ts([\d.]+))?$')   # APP: optional _ts<scale> suffix (LLM tick scale)
POLS = {"cxlb","cxla"}   # device token in place of the SCM policy token
DEVNAME = {"cxlb": "CXL-B", "cxla": "CXL-A"}; NTOK = 4
KEYS = ["bandwidth_gibs","read_bandwidth_gibs","write_bandwidth_gibs","e2e_latency_ns",
        "read_e2e_latency_ns","write_e2e_latency_ns","mpki","wpki","llc_read_misses",
        "llc_writebacks","total_instructions","ipc","cache_hit_rate",
        #   mpki_roi = mpki * total_instructions / (total_instructions - received_flits)
        "received_flits","read_fabric_latency_ns","write_fabric_latency_ns",
        "mmu_page_fault_rate","mmu_hit_rate"]
TT = re.compile(r'HostTraceUpwardCtrl:: Total Instructions: (\d+), Total Ticks: (\d+), Total Cycles \(Host freq\): (\d+), IPC: ([\d.]+)')
PCT = re.compile(r'HostTraceUpwardCtrl:: (Read|Write) {1,2}- Latency pct \(ns\): p50=([\d.]+) p95=([\d.]+) p99=([\d.]+) p999=([\d.]+) max=([\d.]+)')
FAB = re.compile(r'HostTraceUpwardCtrl:: (Read|Write) {1,2}- Fabric lat \(ns, no host-residual\): avg=([\d.]+) p50=([\d.]+) p99=([\d.]+) p999=([\d.]+) max=([\d.]+)')
rows, missing = [], []
for d in sorted(os.listdir(ROOT)):
    m = CELL_RE.match(d)
    if not m: continue
    # policy token may contain '_' (firm_mu2): try known policies greedily
    raw = d[len(PREFIX) + 1:]
    pol = next((p for p in sorted(POLS, key=len, reverse=True) if raw.startswith(p+"_")), None)
    if not pol: continue
    rest = raw[len(pol)+1:]
    wm = re.match(r'^(.+)_t(\d+)(?:_ts([\d.]+))?$', rest)
    wl, n = wm.group(1), int(wm.group(2)); tscale = wm.group(3) or '1.0'
    mj = os.path.join(ROOT, d, "metrics.jsonl")
    bw = os.path.join(ROOT, d, "bw.txt")
    if not os.path.isfile(mj): missing.append(d); continue
    hosts = []
    for line in open(mj, errors="replace"):
        if '"mpki"' not in line: continue
        try: rec = json.loads(line)
        except ValueError: continue
        met = rec.get("metrics", rec)
        met = dict(met); met["_time_ns"] = rec.get("time_ns", "")
        hosts.append(met)
    # percentiles from bw.txt, in host dump order (Read,Write per host)
    bwtxt = open(bw, errors="replace").read() if os.path.isfile(bw) else ""
    pcts = PCT.findall(bwtxt)
    fabs = FAB.findall(bwtxt)
    # last N*2 matches = final dump (bw.txt may repeat interim dumps)
    pcts = pcts[-2*len(hosts):] if hosts else []
    fabs = fabs[-2*len(hosts):] if hosts else []
    tts = TT.findall(bwtxt); tts = tts[-len(hosts):] if hosts else []
    if len(hosts) != n: missing.append(f"{d}(hosts={len(hosts)}!={n})")
    for hid, met in enumerate(hosts):
        row = [wl, pol, n, hid] + [met.get(k, "") for k in KEYS]
        rp = pcts[2*hid] if 2*hid < len(pcts) and pcts[2*hid][0]=="Read" else None
        wp = pcts[2*hid+1] if 2*hid+1 < len(pcts) and pcts[2*hid+1][0]=="Write" else None
        row += list(rp[1:]) if rp else [""]*5
        row += list(wp[1:]) if wp else [""]*5
        rf = fabs[2*hid] if 2*hid < len(fabs) and fabs[2*hid][0]=="Read" else None
        wf = fabs[2*hid+1] if 2*hid+1 < len(fabs) and fabs[2*hid+1][0]=="Write" else None
        row += list(rf[1:]) if rf else [""]*5      # avg p50 p99 p999 max
        row += list(wf[1:]) if wf else [""]*5
        tt = tts[hid] if hid < len(tts) else None
        row += [met.get("_time_ns", ""), tt[1] if tt else "", tt[2] if tt else ""]
        mk = float(met.get("_time_ns") or 0) / 1e9; cell = os.path.join(ROOT, d)
        wall = ""; peak = ""
        try: wall = re.search(r"wall_s=([\d.]+)", open(cell + "/wall.txt").read()).group(1)
        except Exception: pass
        try: peak = re.search(r"peak_mib=(\d+)", open(cell + "/mempeak.txt").read()).group(1)
        except Exception: pass
        qps = f"{100 / mk:.4f}" if (wl.startswith("milvus") and mk > 0) else ""
        tok = NTOK if wl.startswith("llama_decode") else ""; tps = f"{NTOK / mk:.4f}" if (tok and mk > 0) else ""
        row += [DEVNAME.get(pol, pol), f"{mk:.6f}" if mk else "", qps, tok, tps, wall, peak, tscale]
        rows.append(row)
rows.sort(key=lambda r:(r[1], r[2], r[0], r[3]))
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["workload","policy","threads","host_id"] + KEYS +
               [f"read_{p}" for p in ("p50","p95","p99","p999","max")] +
               [f"write_{p}" for p in ("p50","p95","p99","p999","max")] +
               [f"read_fab_{p}" for p in ("avg","p50","p99","p999","max")] +
               [f"write_fab_{p}" for p in ("avg","p50","p99","p999","max")] +
               ["makespan_ns","total_ticks","host_cycles"] +
               ["device","makespan_s","qps","tokens","tokens_per_s","wall_s","peak_mib","trace_tick_scale"])
    w.writerows(rows)
print(f"rows={len(rows)} cells={len({(r[0],r[1],r[2]) for r in rows})} problems={len(missing)}")
for x in missing[:8]: print(" PROB", x)
