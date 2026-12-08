#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Thread-equivalent sweep: load the sim the way the real benchmark does — by thread count, not offered BW.

The real thread sweep adds BW threads; each keeps ~K loads in flight, so outstanding requests (and, past
saturation, latency = outstanding x 64B / BW) grow with the thread count. The Fig 6 harness instead raises
offered BW with a fixed host window N, which pins saturated latency at N x 64B / BW.

Here, for reference thread count t (1 probe + t-1 BW threads):
  t = 1  : idle point — offered 1 GiB/s, host_mlp_reads = K
  t >= 2 : host_mlp_reads = K * (t-1), offered BW well above capacity (100 GiB/s; 30 for cross modes so the
           probe class keeps a usable sample count), so the window — i.e. the thread count — sets the load.
Traces come from tracegen/sweep_bw_lat.gen_trace (same patterns as the harness).
Cross modes use the probe class: load_store -> BW = load (read) BW, latency = store (write) latency;
store_load -> BW = store BW, latency = load latency. (The harness plots total BW/latency for these.)

usage: thread_sweep.py <cxl_a|cxl_b> <cfg.yaml> <out_dir> [--k 40] [--n 60000] [--jobs 8]
writes <out_dir>/<vendor>/combined.csv (ref rows copied from the s0 baseline run) + runs/.
"""
import argparse, csv, os, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO.parent / "common" / "tracegen"))
import sweep_bw_lat as sb  # noqa: E402

BIN = REPO / "build/stand-alone/build_rebuttal/CXL_Universal/bin/CXL_Universal"
MODES = ["read", "write", "mixed", "load_store", "store_load"]
RX_RAW = re.compile(r"HostTraceUpwardCtrl:: (Read|Write) *- Raw e2e lat \(ns, issue->completion incl\. RC\): avg=([\d.]+)")
BASE = {v: HERE.parent / "ref" / f"{v}_thread_sweep_ref.csv" for v in ("cxl_b", "cxl_a")}  # real thread-sweep reference rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vendor", choices=["cxl_b", "cxl_a"])
    ap.add_argument("cfg", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--k", type=int, default=40, help="in-flight loads per BW thread")
    ap.add_argument("--n", type=int, default=60000, help="requests per run")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--bin", default=str(BIN), help="CXL_Universal binary")
    ap.add_argument("--kw", type=int, default=0, help="in-flight writes per BW thread (write window = min(kw*(t-1), nwmax)); 0 = no write window")
    ap.add_argument("--nwmax", type=int, default=0, help="fixed HW write window cap")
    ap.add_argument("--nmax", type=int, default=0, help="fixed HW window cap: N = min(K*(t-1), nmax); 0 = no cap")
    ap.add_argument("--offered-per-thread", type=float, default=0.0,
                    help="if >0: fixed HW window N = --nmax for every t, offered BW = (t-1) x this (GiB/s)")
    ap.add_argument("--threads", default="", help="comma list of thread counts for every mode (default: reference thread counts)")
    ap.add_argument("--write-shift", type=int, default=0,
                    help="address-alignment study: move every WRITE address forward by this many 64B requests in the "
                         "modes that mix reads and writes (mixed, load_store, store_load); 0 = original traces")
    a = ap.parse_args()

    ref_rows = [r for r in csv.DictReader(open(BASE[a.vendor])) if r["source"] == "ref"]
    threads = {m: sorted({int(r["thread_idx"]) for r in ref_rows if r["mode"] == m}) for m in MODES}
    if a.threads:
        threads = {m: [int(x) for x in a.threads.split(",")] for m in MODES}
    cfg_txt = a.cfg.read_text()
    assert re.search(r"^  host_mlp_reads: \d+", cfg_txt, re.M), "cfg needs sim_knobs.host_mlp_reads"
    req = sb.parse_transfer_size(a.cfg)
    out = a.out / a.vendor
    (out / "cfg").mkdir(parents=True, exist_ok=True)

    jobs = []
    for m in MODES:
        for t in threads[m]:
            n_mlp = a.k if t == 1 else a.k * (t - 1)
            if a.nmax > 0:
                n_mlp = min(n_mlp, a.nmax)  # HW MLP window is fixed; extra threads only add demand
            offered = 1.0 if t == 1 else (30.0 if m in ("load_store", "store_load") else 100.0)
            if a.offered_per_thread > 0:
                # fixed-HW-window variant: N is a constant, threads only scale offered BW
                n_mlp = a.nmax
                offered = 1.0 if t == 1 else a.offered_per_thread * (t - 1)
            n_w = 0
            if a.kw > 0:
                n_w = a.kw if t == 1 else a.kw * (t - 1)
                if a.nwmax > 0:
                    n_w = min(n_w, a.nwmax)  # HW write window is fixed
            cfg = out / "cfg" / f"cfg_N{n_mlp}_W{n_w}.yaml"
            if not cfg.exists():
                txt = re.sub(r"^(  host_mlp_reads: )\d+", rf"\g<1>{n_mlp}", cfg_txt, flags=re.M)
                txt = re.sub(r"^  host_mlp_writes: \d+.*\n", "", txt, flags=re.M)
                if n_w > 0:
                    txt = re.sub(r"^(  host_mlp_reads: .*)$", rf"\1\n  host_mlp_writes: {n_w}", txt, flags=re.M)
                cfg.write_text(txt)
            tr = out / "traces" / m / f"t{t:02d}.trace"
            sb.gen_trace(tr, a.n, sb.interval_ps(offered, req), 256 * 1024 * 1024, 0xC0FFEE, m, req)
            if a.write_shift and m in ("mixed", "load_store", "store_load"):
                lines = []
                for l in tr.read_text().split("\n"):
                    p = l.split()
                    if len(p) >= 4 and p[0] == "1":
                        p[1] = f"0x{int(p[1], 16) + a.write_shift * 64:016x}"
                        l = " ".join(p)
                    lines.append(l)
                tr.write_text("\n".join(lines))
            jobs.append((m, t, n_mlp, offered, cfg, tr))

    def run(j):
        m, t, n_mlp, offered, cfg, tr = j
        rundir = out / "runs" / m / f"t{t:02d}"
        r = sb.run_sim(a.bin, str(cfg.resolve()), str(tr.resolve()), rundir)
        # Latency metric = raw e2e (host-window issue -> completion, RC residency included),
        # per class; the harness' "Average latency" subtracts RC-side time, which hides
        # queueing at saturation. Real mixed latency = (load probe + store probe) / 2.
        log = (rundir / "run.log").read_text(errors="ignore")
        raw = {k: float(v) for k, v in RX_RAW.findall(log)}
        rl, wl = raw.get("Read", r["read_lat"]), raw.get("Write", r["write_lat"])
        if m == "load_store":
            bw, lat = r["read_bw"], wl
        elif m == "store_load":
            bw, lat = r["write_bw"], rl
        elif m == "read":
            bw, lat = r["total_bw"], rl
        elif m == "write":
            bw, lat = r["total_bw"], wl
        else:  # mixed 1R1W
            bw, lat = r["total_bw"], (rl + wl) / 2
        return m, t, n_mlp, offered, bw, lat, r

    with ThreadPoolExecutor(a.jobs) as ex:
        res = list(ex.map(run, jobs))

    with open(out / "combined.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "mode", "thread_idx", "bw_gib", "latency_ns", "read_bw", "write_bw", "read_lat", "write_lat"])
        for r in ref_rows:
            w.writerow([r[k] for k in ["source", "mode", "thread_idx", "bw_gib", "latency_ns", "read_bw", "write_bw", "read_lat", "write_lat"]])
        for m, t, n_mlp, offered, bw, lat, r in sorted(res):
            w.writerow(["sim", m, t, f"{bw:.3f}", f"{lat:.1f}", f"{r['read_bw']:.3f}", f"{r['write_bw']:.3f}",
                        f"{r['read_lat']:.1f}", f"{r['write_lat']:.1f}"])
    with open(out / "thread_sweep.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mode", "thread", "host_mlp_reads", "offered_gib", "bw_sim_raw", "lat_ns", "error"])
        for m, t, n_mlp, offered, bw, lat, r in sorted(res):
            w.writerow([m, t, n_mlp, offered, f"{bw:.3f}", f"{lat:.1f}", r["error"]])
    errs = [x for x in res if x[6]["error"]]
    print(f"{len(res)} runs, {len(errs)} errors -> {out/'combined.csv'}")


if __name__ == "__main__":
    main()
