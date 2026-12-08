#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Multi-host cross-interference sweep: Host0 saturated, Host1 BW sweep.

Compares simulator results against cross_host.csv reference data.

Usage:
  # Run sweep + compare:
  python3 fig7_multi_host_sweep.py -l mh_c -o output/mh_c_multihost

  # Use existing sim CSV:
  python3 fig7_multi_host_sweep.py -l mh_c --sim-csv path/to/sweep.csv -o output/mh_c_multihost
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import tempfile
from pathlib import Path
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed

# Import gen_trace from sweep_bw_lat.py (same directory)
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "common" / "tracegen"))
from sweep_bw_lat import gen_trace, interval_ps, GIB

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# ── Reference parsing ──

@dataclass
class CrossHostRef:
    p0_bw_gib: float
    p0_lat_ns: float
    p0_threads: int
    p1_bw_gib: float
    p1_lat_ns: float
    p1_threads: int


def parse_cross_host_csv(path: Path) -> list[CrossHostRef]:
    """Parse cross_host.csv → list of CrossHostRef, sorted by p1_threads."""
    points = []
    with open(path) as f:
        for row in csv.DictReader(f):
            if not row.get("p1_thread_num", "").strip():
                continue
            points.append(CrossHostRef(
                p0_bw_gib=float(row["p0_bw_value"]) / 1024.0,
                p0_lat_ns=float(row["p0_lat_value"]),
                p0_threads=int(row["p0_thread_num"]),
                p1_bw_gib=float(row["p1_bw_value"]) / 1024.0,
                p1_lat_ns=float(row["p1_lat_value"]),
                p1_threads=int(row["p1_thread_num"]),
            ))
    points.sort(key=lambda p: p.p1_threads)

    # Detect trace mode from loadstore_type column
    mode = "read"  # default
    with open(path) as f:
        for row in csv.DictReader(f):
            ls_type = row.get("loadstore_type", row.get("p0_loadstore_type", "")).strip()
            if "READ_WRITE" in ls_type:
                mode = "mixed"
            elif "STORE" in ls_type:
                mode = "write"
            break
    return points, mode


# Trace generation uses gen_trace() from sweep_bw_lat.py


# ── Sim execution ──

# The two hosts of a pooled device use disjoint memory. Each host is one sequential stream here, and
# gen_trace starts every stream on a 1 MiB boundary. Two streams whose start addresses differ by a
# multiple of 512 KiB walk the DRAM in step: once both hosts are saturated they advance at the same
# rate and keep colliding, and the device model delivers 24 instead of 32 GiB/s (MH-CXL-Pooled/Shared-B
# read sweep). A real pair of hosts (many threads, unrelated regions) has no such alignment, so Host 1
# starts half a period (256 KiB) away. Offsets of 128-384 KiB give the same result.
HOST1_ADDR_OFFSET = 256 * 1024


def shift_addresses(trace: Path, offset: int) -> None:
    """Add `offset` bytes to every address of a trace file (lines: cmd addr size tick)."""
    lines = []
    for line in trace.read_text().splitlines():
        f = line.split()
        if len(f) >= 4 and f[1].startswith("0x"):
            f[1] = f"0x{int(f[1], 16) + offset:016x}"
            line = " ".join(f)
        lines.append(line)
    trace.write_text("\n".join(lines) + "\n")


def run_sim(binary: Path, config: Path, trace0: Path, trace1: Path,
            result: Path) -> dict:
    """Run simulator with two traces and parse per-host results."""
    cmd = [
        str(binary), "-c", str(config),
        "-t", str(trace0), str(trace1),
        "-r", str(result),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    output = proc.stdout + proc.stderr

    # Parse per-host bandwidth and latency
    hosts = {}
    lines = output.split("\n")
    current_host = None
    for line in lines:
        if "Device: Host_0" in line:
            current_host = "host0"
        elif "Device: Host_1" in line:
            current_host = "host1"
        if current_host and "Average bandwidth:" in line:
            bw = float(line.split("bandwidth:")[1].split("GiB")[0].strip())
            lat = float(line.split("latency:")[1].split("ns")[0].strip())
            hosts[current_host] = {"bw": bw, "lat": lat}
            current_host = None  # reset after capture
        if "Recv count:" in line and current_host:
            pass  # could parse recv if needed

    return hosts


# ── Sweep ──

def run_sweep(binary: Path, config: Path, ref_points: list[CrossHostRef],
              n_req: int, out_dir: Path, mode: str = "read") -> list[dict]:
    """Run multi-host sweep using reference BW values directly as offered BW."""
    trace_dir = out_dir / "traces"
    runs_dir = out_dir / "runs"
    trace_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)

    results = []

    for idx, ref in enumerate(ref_points):
        p0_bw = ref.p0_bw_gib
        p1_bw = ref.p1_bw_gib

        # Generate trace pair using reference BW values directly
        # Uses same sequential pattern as sweep_bw_lat.py
        host0_trace = trace_dir / f"host0_bw_{p0_bw:.2f}_pt{idx}.trace"
        host1_trace = trace_dir / f"host1_bw_{p1_bw:.2f}_pt{idx}.trace"
        buf = 256 * 1024 * 1024  # 256 MiB
        req_bytes = 64
        p0_ival = interval_ps(max(0.1, p0_bw - 0.5), req_bytes)
        p1_ival = interval_ps(max(0.1, p1_bw - 0.5), req_bytes)
        gen_trace(host0_trace, n_req, p0_ival, buf, 0xC0FFEE, mode, req_bytes,
                  pattern="sequential", block_accesses=16384)
        gen_trace(host1_trace, n_req, p1_ival, buf, 0xC0FFEE + idx, mode, req_bytes,
                  pattern="sequential", block_accesses=16384)
        shift_addresses(host1_trace, HOST1_ADDR_OFFSET)

        run_dir = runs_dir / f"pt{idx:02d}_p0_{p0_bw:.1f}_p1_{p1_bw:.1f}"
        run_dir.mkdir(exist_ok=True)
        result_file = run_dir / "result.txt"

        print(f"  [{idx+1}/{len(ref_points)}] p0_offered={p0_bw:.1f} p1_offered={p1_bw:.1f} GiB/s")
        hosts = run_sim(binary, config, host0_trace, host1_trace, result_file)
        r = {
            "ref_p0_bw": p0_bw,
            "ref_p1_bw": p1_bw,
            "ref_p0_lat": ref.p0_lat_ns,
            "ref_p1_lat": ref.p1_lat_ns,
            "sim_host0_bw": hosts.get("host0", {}).get("bw", 0),
            "sim_host0_lat": hosts.get("host0", {}).get("lat", 0),
            "sim_host1_bw": hosts.get("host1", {}).get("bw", 0),
            "sim_host1_lat": hosts.get("host1", {}).get("lat", 0),
        }
        results.append(r)
        print(f"    sim_host0: BW={r['sim_host0_bw']:.2f} lat={r['sim_host0_lat']:.0f}  "
              f"sim_host1: BW={r['sim_host1_bw']:.2f} lat={r['sim_host1_lat']:.0f}")

    return results


# ── Plotting ──

def plot_comparison(ref_points: list[CrossHostRef], sim_results: list[dict],
                    label: str, out_dir: Path):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Reference
    ref_p1_bw = [p.p1_bw_gib for p in ref_points]
    ref_p0_bw = [p.p0_bw_gib for p in ref_points]
    ref_p1_threads = list(range(1, len(ref_points) + 1))

    # Sim
    sim_p1_bw = [r["sim_host1_bw"] for r in sim_results]
    sim_p0_bw = [r["sim_host0_bw"] for r in sim_results]
    sim_idx = list(range(1, len(sim_results) + 1))

    # Panel 1: Host0 BW vs Host1 BW (interference curve)
    ax = axes[0]
    ax.plot(ref_p1_bw, ref_p0_bw, "o-", color="#1565C0", linewidth=2, markersize=6,
           label="Ref: Host0 BW")
    ax.plot(sim_p1_bw, sim_p0_bw, "s--", color="#FF6F00", linewidth=2, markersize=5,
           label="Sim: Host0 BW")
    # Diagonal reference (equal share)
    max_bw = max(max(ref_p1_bw + ref_p0_bw, default=1), max(sim_p1_bw + sim_p0_bw, default=1)) * 1.1
    ax.plot([0, max_bw], [max_bw, 0], ":", color="gray", alpha=0.5, label="Equal share line")
    ax.set_xlabel("Host1 BW (GiB/s)")
    ax.set_ylabel("Host0 BW (GiB/s)")
    ax.set_title(f"{label.upper()} — Host0 BW vs Host1 BW")
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.set_xlim(0, max_bw)
    ax.set_ylim(0, max_bw)

    # Panel 2: Both hosts BW vs thread index
    ax = axes[1]
    ax.plot(ref_p1_threads, ref_p0_bw, "o-", color="#1565C0", linewidth=2, markersize=6,
           label="Ref: Host0 BW")
    ax.plot(ref_p1_threads, ref_p1_bw, "^-", color="#B71C1C", linewidth=2, markersize=6,
           label="Ref: Host1 BW")
    ax.plot(sim_idx, sim_p0_bw, "s--", color="#FF6F00", linewidth=2, markersize=5,
           label="Sim: Host0 BW")
    ax.plot(sim_idx, sim_p1_bw, "D--", color="#00C853", linewidth=2, markersize=5,
           label="Sim: Host1 BW")
    ax.set_xlabel("Point Index (Ref: thread count, Sim: BW step)")
    ax.set_ylabel("BW (GiB/s)")
    ax.set_title(f"{label.upper()} — Multi-Host BW Sweep")
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

    fig.suptitle(f"{label.upper()} — Multi-Host Cross-Interference", fontsize=14, fontweight="bold")
    plt.tight_layout()
    plot_path = out_dir / "multihost_compare.png"
    plt.savefig(str(plot_path), dpi=150, bbox_inches="tight")
    print(f"Wrote {plot_path}")


# ── Main ──

def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-l", "--label", required=True, help="Device label (mh_c, mh_b, mh_a)")
    p.add_argument("-o", "--out-dir", required=True, type=Path)
    p.add_argument("--sim-csv", type=Path, default=None, help="Existing sim sweep CSV")
    p.add_argument("-c", "--config", type=Path, default=None)
    p.add_argument("--binary", type=Path,
                   default=Path("build/stand-alone/build/CXL_Universal/bin/CXL_Universal"))
    p.add_argument("--n-req", type=int, default=30000)
    args = p.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    # Auto-detect paths
    script_dir = Path(__file__).resolve().parent
    ref_dir = script_dir.parents[1] / "reference" / "data" / "fig7_multi_host" / "hardware" / args.label
    if not ref_dir.is_dir():
        raise FileNotFoundError(f"No reference dir: {ref_dir}")

    cross_host_csv = ref_dir / "cross_host.csv"
    if not cross_host_csv.exists():
        raise FileNotFoundError(f"No cross_host.csv: {cross_host_csv}")

    if args.config is None:
        config_dir = script_dir.parent.parent / "input" / "config" / "validation"
        args.config = config_dir / f"config_{args.label}_master.yaml"
        if not args.config.exists():
            raise FileNotFoundError(f"No config: {args.config}")

    # Parse reference
    ref_points, trace_mode = parse_cross_host_csv(cross_host_csv)
    print(f"[ref] {args.label}: {len(ref_points)} points, mode={trace_mode}, "
          f"p0_threads={ref_points[0].p0_threads}, "
          f"p1_threads={ref_points[0].p1_threads}~{ref_points[-1].p1_threads}")

    # Get sim data
    if args.sim_csv:
        sim_results = []
        with open(args.sim_csv) as f:
            for row in csv.DictReader(f):
                sim_results.append({k: float(v) for k, v in row.items()})
    else:
        print(f"[sweep] Running multi-host sweep for {args.label} (mode={trace_mode})...")
        sim_results = run_sweep(args.binary.resolve(), args.config.resolve(),
                               ref_points, args.n_req, args.out_dir, mode=trace_mode)

    # Save CSV
    csv_path = args.out_dir / "multihost_sweep.csv"
    fieldnames = ["ref_p0_bw", "ref_p1_bw", "ref_p0_lat", "ref_p1_lat",
                  "sim_host0_bw", "sim_host0_lat", "sim_host1_bw", "sim_host1_lat"]
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(sim_results)
    print(f"Wrote {csv_path}")

    # Plot
    try:
        plot_comparison(ref_points, sim_results, args.label, args.out_dir)
    except Exception as e:
        print(f"Plot failed: {e}")


if __name__ == "__main__":
    main()
