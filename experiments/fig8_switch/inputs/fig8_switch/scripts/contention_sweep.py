#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""2-host contention sweep: Host_0 (p0) fixed at 60 threads, Host_1 (p1) swept, both on one device.

Mirrors the real swcxl_switch_multihost run (p0 = cpu_h at 60 threads, p1 = cpu_i at 1..60 threads,
patterns LOAD/LOAD and Mixed 1R1W). Thread-equivalent windows per host (per-host host_mlp_* in the host
template's operation_info): p0 reads N0 (fixed), p1 reads N1 = min(K*(t-1), N1MAX); write windows = reads/2.
t = 1 is the idle probe (offered 1 GiB/s, window K). Offered BW is 100 GiB/s otherwise.

usage: contention_sweep.py <cfg_template.yaml> <out_dir> [--n0 1300] [--k 50] [--n1max 1100] [--jobs 8] [--bin BIN]
writes <out_dir>/contention.csv (sim rows) next to runs/<pattern>/t<NN>/.
Latency = raw e2e per host: read for load, request-weighted r*read + (1-r)*write for mixed (1R1W: r = 0.5). BW is the sim meter (decimal GB/s)
divided by 1.0737 -> GiB/s.
"""
import argparse, csv, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO.parent / "common" / "tracegen"))
import sweep_bw_lat as sb  # noqa: E402

BIN = REPO / "build/stand-alone/build_switch/CXL_Universal/bin/CXL_Universal"
U = 1.0737
THREADS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 30, 40, 50, 60]
PATTERNS = {"load": "read", "mixed": "mixed"}  # ref pattern -> trace-gen mode
RX_HOST = re.compile(r"Device: (Host_\d), Device ID: \d+, Dump: HostTraceUpwardCtrl:: Average bandwidth:\s*([\d.]+)GiB/s")
RX_RAW = re.compile(r"HostTraceUpwardCtrl:: (Read|Write) *- Raw e2e lat \(ns, issue->completion incl\. RC\): avg=([\d.]+)")


def gen_random_trace(path, n, ival_ps, buf, seed, mode, req=64):
    """Uniform random addresses in a buf-byte region (real contention runs are LOAD/MIXED _RAND);
    mixed = R,W alternating per request. sweep_bw_lat.gen_trace's mixed mode ignores its pattern arg."""
    import random
    rng = random.Random(seed); mask = ~(req - 1) & 0xFFFFFFFFFFFFFFFF
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write(f"# {mode} random trace (uniform in {buf >> 20} MiB), n={n}, interval={ival_ps}ps, data_size={req}B\n# cmd addr size tick\n")
        t = 2
        for i in range(n):
            cmd = 0 if mode == "read" else (1 if mode == "write" else i % 2)
            f.write(f"{cmd} 0x{rng.randrange(0, buf) & mask:016x} {req} {t}\n"); t += ival_ps


def check_conservation(log_text):
    """Per-host message conservation through the switch: sent == received (R/W by class), pending 0, and the
    switch lane buses forwarded exactly each host's REQ/RWD from its USP and its DRS/NDR back to that USP.
    Returns a list of failed check names (empty = ok)."""
    hosts = re.findall(r"Device: (Host_\d), Device ID: \d+, Dump: HostTraceUpwardCtrl::[\s\S]*?Recv count: read=(\d+) write=(\d+) total=(\d+)", log_text)
    sent = re.findall(r"HostTraceDownwardModule: sent=(\d+) pending_read=(\d+) pending_write=(\d+)", log_text)
    bus = {}
    for ch, body in re.findall(r"Switch_A_bus_(\w+) \[\w+\]([^\n]*)", log_text):
        for i, o, b, a in re.findall(r"in(\d)->out(\d): (\d+)/(\d+) blocked", body):
            bus[(ch, int(i), int(o))] = int(a) - int(b)
    fails = []
    for k, (h, r, w, tot) in enumerate(hosts):
        r, w, tot = int(r), int(w), int(tot)
        if k >= len(sent): fails.append(f"{h} no sent line"); continue
        s, pr, pw = map(int, sent[k]); usp = int(h[-1])
        if s != tot: fails.append(f"{h} sent {s} != recv {tot}")
        if pr or pw: fails.append(f"{h} pending {pr}/{pw}")
        dsp = max((o for (_, _, o) in bus), default=2)
        for name, key, n in (("REQ", ("M2S_REQ", usp, dsp), r), ("RWD", ("M2S_RWD", usp, dsp), w),
                             ("DRS", ("S2M_DRS", dsp, usp), r), ("NDR", ("S2M_NDR", dsp, usp), w)):
            if key in bus and bus[key] != n: fails.append(f"{h} {name} fwd {bus[key]} != {n}")
    return fails


def parse_hosts(log_text):
    """-> {host: (bw_gb_decimal, read_raw, write_raw)} from the per-host dump blocks."""
    out = {}
    blocks = list(RX_HOST.finditer(log_text))
    for i, m in enumerate(blocks):
        end = blocks[i + 1].start() if i + 1 < len(blocks) else len(log_text)
        raw = {k: float(v) for k, v in RX_RAW.findall(log_text[m.end():end])}
        out[m.group(1)] = (float(m.group(2)), raw.get("Read", 0.0), raw.get("Write", 0.0))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cfg", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--n0", type=int, default=1300)
    ap.add_argument("--k", type=int, default=50)
    ap.add_argument("--n1max", type=int, default=1100)
    ap.add_argument("--n", type=int, default=60000)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--wratio", type=float, default=0.5, help="write window = wratio x read window")
    ap.add_argument("--patterns", default="load,mixed", help="comma list of patterns to run")
    ap.add_argument("--bin", default=str(BIN))
    ap.add_argument("--windows-from-ref", action="store_true",
                    help="thread-equivalent windows from the single-host refs: p0 = cpu_h at 60 threads, p1(t) = cpu_i at t "
                         "threads, N = BW x lat / 64 B per mode (load: read mode, mixed: mixed mode split by --wratio as reads:writes)")
    ap.add_argument("--p0-host", default="cpu_h"); ap.add_argument("--p1-host", default="cpu_i")
    ap.add_argument("--threads", default="", help="comma list of p1 thread counts (default: 1..10,20,30,40,50,60)")
    ap.add_argument("--window-scale", type=float, default=1.0,
                    help="multiply every host window (reads and writes, both hosts, t>=2) by this; 0.8 = real contention in-flight / single-host in-flight")
    ap.add_argument("--p1-offset", type=lambda x: int(x, 0), default=0,
                    help="add this byte offset to every p1 address (sequential: avoid lock-step identical streams; e.g. 0x4025000)")
    ap.add_argument("--pattern", default="sequential", choices=["sequential", "random"],
                    help="address pattern of both hosts' traces (real contention runs are MIXED_RAND -> random)")
    a = ap.parse_args()

    def ref_inflight(host, mode):
        rows = [r for r in csv.DictReader(open(HERE.parent / "ref" / f"{host}_thread_sweep_ref.csv")) if r["source"] == "ref" and r["mode"] == mode]
        return {int(r["thread_idx"]): float(r["bw_gib"]) * 1.0737e9 * float(r["latency_ns"]) * 1e-9 / 64 for r in rows}

    tpl = a.cfg.read_text()
    for key in ("__N0R__", "__N0W__", "__N1R__", "__N1W__"):
        assert key in tpl, f"template lacks {key}"
    req = sb.parse_transfer_size(a.cfg)
    (a.out / "cfg").mkdir(parents=True, exist_ok=True)
    jobs = []
    for pat, mode in PATTERNS.items():
        if pat not in a.patterns.split(","):
            continue
        if a.windows_from_ref:
            ref_mode = "read" if pat == "load" else "mixed"
            n0_tot = ref_inflight(a.p0_host, ref_mode)[60]
            p1_tab = ref_inflight(a.p1_host, ref_mode)
        threads = [int(x) for x in a.threads.split(",")] if a.threads else THREADS
        for t in threads:
            if a.windows_from_ref:
                # mixed 1R1W: split the total in-flight 1:1 (wratio is the write share of the total); load: all reads
                if pat == "load":
                    n0r, n0w = round(n0_tot), 1
                    n1 = a.k if t == 1 else round(p1_tab[t]); n1r, n1w = n1, 1
                else:
                    n0r, n0w = round(n0_tot * (1 - a.wratio)), max(round(n0_tot * a.wratio), 1)
                    n1 = a.k if t == 1 else round(p1_tab[t]); n1r, n1w = max(round(n1 * (1 - a.wratio)), 1), max(round(n1 * a.wratio), 1)
            else:
                n1 = a.k if t == 1 else min(a.k * (t - 1), a.n1max)
                n0r, n0w = a.n0, max(int(a.n0 * a.wratio), 1); n1r, n1w = n1, max(int(n1 * a.wratio), 1)
            if a.window_scale != 1.0 and t > 1:
                n0r, n0w = max(round(n0r * a.window_scale), 1), max(round(n0w * a.window_scale), 1)
                n1r, n1w = max(round(n1r * a.window_scale), 1), max(round(n1w * a.window_scale), 1)
            cfg = a.out / "cfg" / f"cfg_{pat}_t{t:02d}_N0{n0r}_{n0w}_N1{n1r}_{n1w}.yaml"
            cfg.write_text(tpl.replace("__N0R__", str(n0r)).replace("__N0W__", str(n0w))
                           .replace("__N1R__", str(n1r)).replace("__N1W__", str(n1w)))
            offered1 = 1.0 if t == 1 else 100.0
            tr0 = a.out / "traces" / pat / "p0.trace"
            tr1 = a.out / "traces" / pat / f"p1_t{t:02d}.trace"
            if a.pattern == "random":
                if not tr0.exists():
                    gen_random_trace(tr0, a.n, sb.interval_ps(100.0, req), 256 * 1024 * 1024, 0xC0FFEE, mode, req)
                gen_random_trace(tr1, a.n, sb.interval_ps(offered1, req), 256 * 1024 * 1024, 0xBEEF00 + t, mode, req)
            else:
                if not tr0.exists():
                    sb.gen_trace(tr0, a.n, sb.interval_ps(100.0, req), 256 * 1024 * 1024, 0xC0FFEE, mode, req)
                sb.gen_trace(tr1, a.n, sb.interval_ps(offered1, req), 256 * 1024 * 1024, 0xBEEF00 + t, mode, req)
                if a.p1_offset:
                    out = []
                    for line in tr1.read_text().splitlines(keepends=True):
                        if line.startswith("#"): out.append(line); continue
                        c, ad, sz, tk = line.split(); out.append(f"{c} 0x{int(ad, 16) + a.p1_offset:016x} {sz} {tk}\n")
                    tr1.write_text("".join(out))
            jobs.append((pat, t, n1, cfg, tr0, tr1))

    def run(j):
        pat, t, n1, cfg, tr0, tr1 = j
        rundir = a.out / "runs" / pat / f"t{t:02d}"
        rundir.mkdir(parents=True, exist_ok=True)
        with open(rundir / "run.log", "w") as log:
            subprocess.run([a.bin, "--config", str(cfg.resolve()), "--trace", str(tr0.resolve()),
                            "--trace", str(tr1.resolve()), "--result", "bw.txt"],
                           cwd=rundir, stdout=log, stderr=subprocess.STDOUT, timeout=600)
        log_text = (rundir / "run.log").read_text(errors="ignore")
        hosts = parse_hosts(log_text)
        fails = check_conservation(log_text)
        if fails: print(f"CONSERVATION FAIL {pat} t{t}: {fails}")
        row = [pat, t, n1]
        for h in ("Host_0", "Host_1"):
            bw, rl, wl = hosts.get(h, (0.0, 0.0, 0.0))
            # mixed = request-weighted mean; 1R1W pattern -> r = 0.5 (equal to the plain mean). Real probe is a load probe,
            # so a read-only comparison is also valid: rl.
            rr = 0.5
            lat = rl if pat == "load" else rr * rl + (1 - rr) * wl
            row += [f"{bw / U:.3f}", f"{lat:.1f}"]
        return row

    with ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(run, jobs))
    with open(a.out / "contention.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pattern", "p1_threads", "p1_window", "p0_bw_gib", "p0_lat_ns", "p1_bw_gib", "p1_lat_ns"])
        w.writerows(sorted(rows, key=lambda r: (r[0], r[1])))
    print(f"{len(rows)} runs -> {a.out / 'contention.csv'} (per-host message conservation checked; failures printed above)")


if __name__ == "__main__":
    main()
