#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""BW-latency sweep: Read / Write / 1R1W in one run.

Generates random traces at various offered BWs, runs the simulator for each,
and produces a CSV + PNG plot.

Usage:
  python3 sweep_bw_lat.py \\
      --config input/config/validation/config_cxl_a_dimm_only.yaml \\
      --label dimm_only \\
      --out-dir output/validation/dimm_sweep

  python3 sweep_bw_lat.py \\
      --config input/config/validation/config_cxl_b_master.yaml \\
      --label cxl_type3 \\
      --out-dir output/validation/cxl_sweep \\
      --mode all
"""
from __future__ import annotations

import argparse
import csv
import random
import re
import subprocess
import time
from pathlib import Path

# ── Regex for parsing sim output ──
RE_BW_T = re.compile(r"Dump: HostTraceUpwardCtrl:: Average bandwidth:\s*([\d.]+)GiB/s,\s*Average latency:\s*([\d.]+)ns")
RE_BW_R = re.compile(r"Read\s+-\s+Average bandwidth:\s*([\d.]+)GiB/s,\s*Average latency:\s*([\d.]+)ns")
RE_BW_W = re.compile(r"Write\s+-\s+Average bandwidth:\s*([\d.]+)GiB/s,\s*Average latency:\s*([\d.]+)ns")
RE_RECV = re.compile(r"Recv count: read=(\d+) write=(\d+) total=(\d+)")

GIB = 1 << 30


def parse_transfer_size(config_path: Path) -> int:
    """Parse dq_num_per_ch and BL from config YAML to compute transfer size."""
    import yaml
    with open(config_path) as f:
        cfg = yaml.safe_load(f)
    # Search for ddr_memory_info in component_templates
    dq = 32  # default
    bl = 16  # default
    if "component_templates" in cfg:
        for key, val in cfg["component_templates"].items():
            if isinstance(val, dict):
                if "dq_num_per_ch" in val:
                    dq = int(val["dq_num_per_ch"])
                if "BL" in val:
                    bl = int(val["BL"])
    transfer = dq * bl // 8
    return transfer


def interval_ps(bw_gib: float, req_bytes: int) -> int:
    if bw_gib <= 0:
        return 10**9
    return max(2, int(round(req_bytes / (bw_gib * GIB) * 1e12)))


def gen_trace(path: Path, n: int, ival: int, buf: int, seed: int,
              mode: str, req_bytes: int,
              pattern: str = "sequential", block_accesses: int = 16384) -> None:
    """Generate trace.
    mode: read / write / mixed / load_store / store_load
    pattern: random / sequential
      - random: random address per access, mixed = R-W-R-W (per-flit alternation)
      - sequential: contiguous +64B addresses within block, mixed = 8192R→8192W→... (block alternation)
    """
    rng = random.Random(seed)
    mask = ~(req_bytes - 1) & 0xFFFFFFFFFFFFFFFF
    path.parent.mkdir(parents=True, exist_ok=True)

    if mode in ("load_store", "store_load"):
        # Ratio-based cross mode: single address stream, cmd flipped by load:store ratio.
        # load_store: BW axis = load, latency measured on store
        #   → mostly load (read), few store (write) → ratio = load_ratio : store_ratio
        # store_load: BW axis = store, latency measured on load
        #   → mostly store (write), few load (read)
        #
        # Ratio comes from offered BW vs 1 GiB/s probe:
        #   load_store: load_ratio = offered_bw, store_ratio = 1.0
        #   store_load: store_ratio = offered_bw, load_ratio = 1.0
        # We scale to integers by multiplying by 10 to support decimals.
        if mode == "load_store":
            load_ratio = max(0.1, ival)  # reuse ival as proxy; recalc from bw below
            # Actually compute from offered BW: ratio = bw : 1.0
            # offered BW is encoded in ival, recover it
            load_bw = req_bytes / (ival * 1e-12) / GIB if ival > 0 else 1.0
            store_bw = 0.1
        else:
            store_bw_val = req_bytes / (ival * 1e-12) / GIB if ival > 0 else 1.0
            load_bw = 0.1
            store_bw = store_bw_val

        # Scale ratios to integers (multiply by 10 for decimal support)
        scale = 10
        load_count = max(1, int(round(load_bw * scale)))
        store_count = max(1, int(round(store_bw * scale)))
        total_period = load_count + store_count

        # Combined BW for interval calculation
        combined_bw = load_bw + store_bw
        combined_ival = interval_ps(combined_bw, req_bytes)

        addr_gen = _make_addr_generator(rng, buf, mask, req_bytes, pattern, block_accesses)
        with path.open("w") as f:
            f.write(f"# {mode} {pattern} trace, n={n}, "
                    f"load_ratio={load_bw:.1f}, store_ratio={store_bw:.1f}, "
                    f"period={load_count}L+{store_count}S={total_period}, "
                    f"interval={combined_ival}ps, data_size={req_bytes}B\n")
            f.write("# cmd addr size tick\n")
            tick = 2
            for i in range(n):
                phase = i % total_period
                if mode == "load_store":
                    cmd = 0 if phase < load_count else 1  # load first, then store
                else:
                    cmd = 1 if phase < store_count else 0  # store first, then load
                a = next(addr_gen)
                f.write(f"{cmd} 0x{a:016x} {req_bytes} {tick}\n")
                tick += combined_ival
    else:
        # Single/mixed mode
        addr_gen = _make_addr_generator(rng, buf, mask, req_bytes, pattern, block_accesses)
        with path.open("w") as f:
            f.write(f"# {mode} {pattern} trace, n={n}, interval={ival}ps, "
                    f"data_size={req_bytes}B\n")
            f.write("# cmd addr size tick\n")
            tick = 2
            # Mixed 1R1W: R-W-R-W with separate address regions
            # R uses base 0x1200000 + sequential
            # W uses base 0x1300000 + sequential (1MB separated → different bank/row)
            read_base = 0x1200000
            write_base = 0x1300000
            read_idx = 0
            write_idx = 0
            for i in range(n):
                if mode == "read":
                    cmd = 0
                    a = next(addr_gen)
                elif mode == "write":
                    cmd = 1
                    a = next(addr_gen)
                else:  # mixed: R-W-R-W
                    cmd = i % 2
                    if pattern == "random":
                        # uniform random for both classes (real MIXED_RAND benchmark); the sequential
                        # branch below keeps the original separated R/W regions bit-for-bit
                        a = next(addr_gen)
                    elif cmd == 0:  # read
                        a = (read_base + read_idx * req_bytes) % buf
                        read_idx += 1
                    else:         # write
                        a = (write_base + write_idx * req_bytes) % buf
                        write_idx += 1
                f.write(f"{cmd} 0x{a:016x} {req_bytes} {tick}\n")
                tick += ival


def _gen_address(rng: random.Random, buf: int, mask: int, req_bytes: int,
                 pattern: str, block_accesses: int, idx: int) -> int:
    """Generate a single address for the given pattern and index."""
    if pattern == "sequential":
        stride = req_bytes
        block_size = block_accesses * stride
        num_blocks = max(1, buf // block_size)
        block_idx = idx // block_accesses
        addr_in_block = idx % block_accesses
        # Deterministic block order from rng seed (same seed = same order)
        base = (hash((rng.getstate()[1][0], block_idx)) % num_blocks) * block_size
        return (base + addr_in_block * stride) % buf
    else:
        return rng.randrange(buf) & mask


def _make_addr_generator(rng: random.Random, buf: int, mask: int, req_bytes: int,
                         pattern: str, block_accesses: int):
    """Yield addresses for the given pattern."""
    if pattern == "sequential":
        stride = req_bytes
        block_size = block_accesses * stride
        num_blocks = max(1, buf // block_size)
        block_order = list(range(num_blocks))
        rng.shuffle(block_order)
        block_idx = 0
        addr_in_block = 0
        while True:
            base = block_order[block_idx % len(block_order)] * block_size
            a = (base + addr_in_block * stride) % buf
            yield a
            addr_in_block += 1
            if addr_in_block >= block_accesses:
                addr_in_block = 0
                block_idx += 1
    else:
        while True:
            yield rng.randrange(buf) & mask


def run_sim(binary: str, cfg: str, trace: str, rundir: Path) -> dict:
    rundir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    proc = subprocess.run(
        [binary, "-c", cfg, "-t", trace, "-r", "result.txt"],
        capture_output=True, text=True, cwd=rundir, timeout=900)
    wall = time.perf_counter() - t0
    log = proc.stdout + proc.stderr
    (rundir / "run.log").write_text(log)
    mt = RE_BW_T.search(log)
    mr = RE_BW_R.search(log)
    mw = RE_BW_W.search(log)
    rv = RE_RECV.search(log)
    return {
        "total_bw": float(mt.group(1)) if mt else 0,
        "total_lat": float(mt.group(2)) if mt else 0,
        "read_bw": float(mr.group(1)) if mr else 0,
        "read_lat": float(mr.group(2)) if mr else 0,
        "write_bw": float(mw.group(1)) if mw else 0,
        "write_lat": float(mw.group(2)) if mw else 0,
        "recv_r": int(rv.group(1)) if rv else 0,
        "recv_w": int(rv.group(2)) if rv else 0,
        "wall": round(wall, 2),
        "error": "Error during initialization" in log or proc.returncode != 0,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-c", "--config", required=True, type=Path)
    p.add_argument("-l", "--label", required=True, help="label for CSV/plot")
    p.add_argument("-o", "--out-dir", required=True, type=Path)
    p.add_argument("--binary",
                   default="build/stand-alone/build/CXL_Universal/bin/CXL_Universal", type=Path)
    p.add_argument("--bw-grid",
                   default="0.5,1,2,4,6,8,10,12,14,16,18,20,22,24,25,26,27,28,30,40,50,60,100",
                   help="comma-separated offered BW points in GiB/s")
    p.add_argument("--n-req", type=int, default=20000)
    p.add_argument("--buf-mib", type=int, default=256)
    p.add_argument("--seed", type=int, default=0xC0FFEE)
    p.add_argument("-m", "--mode", default="all",
                   choices=["read", "write", "mixed", "load_store", "store_load", "all", "all_cross"],
                   help="which workloads to run (default: all)")
    p.add_argument("--pattern", default="sequential",
                   choices=["random", "sequential"],
                   help="address pattern (default: sequential)")
    p.add_argument("--block-accesses", type=int, default=16384,
                   help="accesses per block for sequential (default: 16384)")
    args = p.parse_args()

    binary = str(args.binary.resolve())
    config_path = args.config.resolve()
    config = str(config_path)

    # Build output dir: <out-dir>/<YYYYMMDD_HHMMSS>-<commit_sha>-<label>/
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    try:
        sha = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        sha = "unknown"
    session_name = f"{timestamp}-{sha}-{args.label}"
    out = args.out_dir / session_name
    out.mkdir(parents=True, exist_ok=True)
    print(f"[output] {out}")
    buf_bytes = args.buf_mib * 1024 * 1024
    bw_points = [float(x) for x in args.bw_grid.split(",") if x.strip()]

    # Parse transfer size from config (dq_num_per_ch * BL / 8)
    req_bytes = parse_transfer_size(config_path)
    print(f"[{args.label}] transfer_size={req_bytes}B (from config)")

    if args.mode == "all":
        modes = ["read", "write", "mixed"]
    elif args.mode == "all_cross":
        modes = ["read", "write", "mixed", "load_store", "store_load"]
    else:
        modes = [args.mode]

    # ── Generate traces ──
    traces = {}
    for mode in modes:
        for bw in bw_points:
            ival = interval_ps(bw, req_bytes)
            tp = out / "traces" / mode / f"bw_{bw:06.2f}.trace"
            gen_trace(tp, args.n_req, ival, buf_bytes, args.seed, mode, req_bytes,
                      pattern=args.pattern, block_accesses=args.block_accesses)
            traces[(mode, bw)] = (tp, ival)
    print(f"[{args.label}] generated traces for {len(modes)} modes x {len(bw_points)} BW points"
          f" (pattern={args.pattern})")

    # ── Run sweeps ──
    all_rows = []
    for mode in modes:
        mode_desc = {"read": "READ (BW:Load, Lat:Load)",
                     "write": "WRITE (BW:Store, Lat:Store)",
                     "mixed": "MIXED (1R1W)",
                     "load_store": "CROSS (BW:Load, Lat:Store)",
                     "store_load": "CROSS (BW:Store, Lat:Load)"}.get(mode, mode.upper())
        print(f"\n--- {mode_desc} ---")
        for bw in bw_points:
            tp, ival = traces[(mode, bw)]
            rundir = out / "runs" / mode / f"bw_{bw:06.2f}"
            r = run_sim(binary, config, str(tp.resolve()), rundir)
            row = {
                "label": args.label, "mode": mode,
                "offered_bw": bw, "interval_ps": ival,
                **r,
            }
            all_rows.append(row)
            err = " ERROR" if r["error"] else ""
            print(f"  offered={bw:6.2f}  total={r['total_bw']:6.2f}  lat={r['total_lat']:7.1f}  "
                  f"R={r['read_bw']:5.2f}/{r['read_lat']:6.1f}  "
                  f"W={r['write_bw']:5.2f}/{r['write_lat']:6.1f}{err}")

    # ── Write CSV ──
    csv_path = out / "sweep.csv"
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    print(f"\nWrote {csv_path}")

    # ── Plot ──
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 3, figsize=(22, 7))

        # Collect per-mode data
        data = {}
        for mode in modes:
            rows = [r for r in all_rows if r["mode"] == mode]
            data[mode] = {
                "bw": [r["total_bw"] for r in rows],
                "lat": [r["total_lat"] for r in rows],
                "r_bw": [r["read_bw"] for r in rows],
                "r_lat": [r["read_lat"] for r in rows],
                "w_bw": [r["write_bw"] for r in rows],
                "w_lat": [r["write_lat"] for r in rows],
            }

        colors = {"read": "#2196F3", "write": "#FF5722", "mixed": "#4CAF50",
                  "load_store": "#FF9800", "store_load": "#9C27B0"}
        markers = {"read": "o", "write": "s", "mixed": "^",
                   "load_store": "D", "store_load": "v"}
        labels = {"read": "Read Only", "write": "Write Only", "mixed": "1R1W (total)",
                  "load_store": "BW:Load + Lat:Store", "store_load": "BW:Store + Lat:Load"}

        # Panel 1: BW vs Latency (all modes)
        ax = axes[0]
        for mode in modes:
            d = data[mode]
            ax.plot(d["bw"], d["lat"], f'{markers[mode]}-',
                    color=colors[mode], linewidth=2, markersize=5, label=labels[mode])
        ax.set_xlabel("Achieved BW (GiB/s)", fontsize=12)
        ax.set_ylabel("E2E Latency (ns)", fontsize=12)
        ax.set_title("BW vs Latency", fontsize=14, fontweight='bold')
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0)

        # Panel 2: Offered vs Achieved BW
        ax = axes[1]
        offered = bw_points
        for mode in modes:
            d = data[mode]
            ax.plot(offered[:len(d["bw"])], d["bw"], f'{markers[mode]}-',
                    color=colors[mode], linewidth=2, markersize=5, label=labels[mode])
        ax.plot([0, max(offered)], [0, max(offered)], 'k--', alpha=0.3, label='ideal')
        ax.set_xlabel("Offered BW (GiB/s)", fontsize=12)
        ax.set_ylabel("Achieved BW (GiB/s)", fontsize=12)
        ax.set_title("Offered vs Achieved", fontsize=14, fontweight='bold')
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)

        # Panel 3: 1R1W detail (if mixed was run)
        ax = axes[2]
        if "mixed" in data:
            d = data["mixed"]
            ax.plot(d["r_bw"], d["r_lat"], 'o-', color='#2196F3', linewidth=2, markersize=5, label='1R1W Read')
            ax.plot(d["w_bw"], d["w_lat"], 's-', color='#FF5722', linewidth=2, markersize=5, label='1R1W Write')
            ax.plot(d["bw"], d["lat"], '^--', color='#4CAF50', linewidth=1.5, markersize=4, alpha=0.6, label='1R1W Total')
            if "read" in data:
                ax.plot(data["read"]["bw"], data["read"]["lat"], 'x--',
                        color='#90CAF9', linewidth=1, alpha=0.4, label='Read-only (ref)')
        ax.set_xlabel("Achieved BW (GiB/s)", fontsize=12)
        ax.set_ylabel("E2E Latency (ns)", fontsize=12)
        ax.set_title("1R1W Detail: R vs W", fontsize=14, fontweight='bold')
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0)

        fig.suptitle(f"{args.label} — BW vs Latency (n={args.n_req}, buf={args.buf_mib}MiB)",
                     fontsize=15, fontweight='bold', y=1.02)
        plt.tight_layout()
        plot_path = out / "sweep_plot.png"
        plt.savefig(str(plot_path), dpi=150, bbox_inches='tight')
        print(f"Wrote {plot_path}")
    except ImportError:
        print("matplotlib not available, skipping plot")


if __name__ == "__main__":
    main()
