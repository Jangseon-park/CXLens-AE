#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""the simulator DDR5 Mbps sweep vs JEDEC spec.

For each Mbps rate supported by the simulator's timing table, generate sync
traces (row_hit, row_miss, bank_rr) where requests are spaced 50 ns
apart (no queue buildup), measure the simulator's "Memory Access" latency per
request, and compare against the theoretical JEDEC DDR5 latency
computed from the simulator's timing spec generator table.

Theoretical formulas (single-bank synchronous access, 64-bit sub-chan):
  row_hit  = nCL * tCK + nBL * tCK
  row_miss = (nRP + nRCD + nCL + nBL) * tCK
where nCL = ceil(tCL_ns / tCK) (same for nRCD, nRP), nBL = BL/2 = 8
for BL16, tCK = 2000/Mbps ns.

Outputs comparison.csv with per-rate measured vs theory and prints a
summary table.
"""
from __future__ import annotations

import argparse
import csv
import math
import re
import shutil
import subprocess
import time
from pathlib import Path

# JEDEC / the simulator timing table (ns) — must match
# src/core/cpp/memories/mem_spec_generator.cpp
# Each tuple: (min_mbps_inclusive, max_mbps_exclusive, tXX_ns)
NCL_TABLE = [
    (3200, 3600, 16.25),
    (3600, 4000, 16.666),
    (4000, 4400, 16.363),
    (4400, 4800, 16.0),
    (4800, 5200, 16.666),
    (5200, 5600, 16.153),
    (5600, 6000, 16.428),
    (6000, 6400, 16.0),
    (6400, 6800, 16.25),
    (6800, 7200, 16.47),
    (7200, 7600, 16.111),
    (7600, 8000, 16.315),
    (8000, 8400, 16.0),
    (8400, 8800, 16.19),
]
# nRCD / nRP use the same numbers as nCL in the the simulator table.

BL = 16     # yaml BL
NBL_CYC = BL // 2   # post-halving, which is what time_table_generator uses

# NOTE: input_parser subtracts 400 from the YAML Mbps before storing
# (input_parser.cpp:478, pre-existing tuning offset). All timing lookups
# use internal_mbps = yaml_mbps - 400. We expose the yaml labels to the
# user (what you put in config) but compute theoretical spec values from
# the internal rate so the comparison is apples-to-apples with what
# the simulator actually simulates.
MBPS_OFFSET = 400

YAML_RATES = [3600, 4000, 4400, 4800, 5200, 5600, 6000, 6400,
              6800, 7200, 7600, 8000, 8400, 8800]


def lookup_ns(rate: int) -> float:
    for lo, hi, v in NCL_TABLE:
        if lo <= rate < hi:
            return v
    raise KeyError(f"rate {rate} out of table range")


def theory(yaml_rate: int) -> dict:
    internal_rate = yaml_rate - MBPS_OFFSET
    tck = 2000.0 / internal_rate
    t_ns = lookup_ns(internal_rate)
    ncl_cyc = math.ceil(t_ns / tck)
    # nRCD/nRP share the same table in the simulator
    nrp_cyc = ncl_cyc
    nrcd_cyc = ncl_cyc
    row_hit_ns  = (ncl_cyc + NBL_CYC) * tck
    row_miss_ns = (nrp_cyc + nrcd_cyc + ncl_cyc + NBL_CYC) * tck
    return {
        "internal_rate": internal_rate,
        "tCK_ns": round(tck, 4),
        "nCL_cyc": ncl_cyc,
        "nRCD_cyc": nrcd_cyc,
        "nRP_cyc": nrp_cyc,
        "theory_row_hit_ns":  round(row_hit_ns, 3),
        "theory_row_miss_ns": round(row_miss_ns, 3),
    }


TRACE_SPACING_PS = 50_000


def gen_sync_traces(out_dir: Path, n: int = 1000) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    patterns = {
        "row_hit":  [i * 4 for i in range(n)],
        # alternating rows of same bank (stride 2**17 = 131072)
        "row_miss": [(i % 2) * (1 << 17) for i in range(n)],
        # rotate 16 banks (bg bits 6..7, bank bits 15..16)
        "bank_rr":  [((i % 4) << 6) | (((i // 4) % 4) << 15) for i in range(n)],
    }
    paths = {}
    for name, addrs in patterns.items():
        p = out_dir / f"{name}.trace"
        with p.open("w") as f:
            f.write(f"# sync {name} n={n}\n# Format: cmd addr size tick\n")
            t = 2
            for a in addrs:
                f.write(f"0 0x{a:016x} 64 {t}\n")
                t += TRACE_SPACING_PS
        paths[name] = p
    return paths


CFG_TEMPLATE = """\
component_templates:
  ddr_memory_info: &ddr_memory_info
    addr_map_seq: "ch_rank_row_bank_col_bankgroup"
    page_size_byte: 1024
    dq_num_per_ch: 32
    dq_num_per_pkg: 4
    channel: 1
    rank: 1
    bank_group: 4
    bank_num_per_group: 4
    Mbps: {rate}
    BL: 16
    self_refresh_enable: 0
    open_page_mode: 1
    bank_interleave: 0
    mem_mode: 0
    t_ras_enable: 1

  host_trace_template: &host_trace_template
    device_type: "host_trace_model"
    operation_info:
      freq: 5000000000
    network_info:
      routing_types: [ "id_based" ]
      pcie_gen: 0
      input_queue_size: 4
      output_queue_size: 4
      ports_num: 1
      latency: 1
      lane_width: 4
      cxl_ctrl_config:
        ctrl_type: "basic"
        credit_config:
          m2s_req: 8
          m2s_rwd: 4
          m2s_birsp: 4
          s2m_ndr: 8
          s2m_drs: 4
          s2m_bisnp: 4
    device_memory_info:
      type: "none"
      size: 0

  rc_hub_template: &rc_hub_template
    device_type: "root_complex_hub"
    operation_info:
      freq: 1000000000000
    network_info:
      routing_types: [ "id_based" ]
      pcie_gen: 6
      input_queue_size: 4
      output_queue_size: 4
      ports_num: 5
      latency: 1
      lane_width: 16
      cxl_ctrl_config:
        ctrl_type: "basic"
        credit_config:
          m2s_req: 8
          m2s_rwd: 4
          m2s_birsp: 4
          s2m_ndr: 8
          s2m_drs: 4
          s2m_bisnp: 4
    device_memory_info:
      type: "none"
      size: 0

  dimm_dram_endpoint_template: &dimm_dram_endpoint_template
    device_type: "dimm_dram_device"
    operation_info:
      freq: 10000000000
    network_info:
      routing_types: [ "id_based" ]
      pcie_gen: 0
      input_queue_size: 12
      output_queue_size: 12
      ports_num: 1
      cxl_device_type: "none"
      latency: 1
      lane_width: 1
    device_memory_info:
      type: "ddr5"
      size: 2147483648
      input_queue_size: 5
      output_queue_size: 5
      <<: *ddr_memory_info
      memory_info:
        freq: 800000000000
        latency: 1
        input_queue_size: 30
        output_queue_size: 30
      memory_ctrl_info:
        freq: 800000000000
        latency: 1
        queue_size: 5
      memory_device_info:
        freq: 800000000000
        latency: 1
        msg_queue_size: 5
        cmd_queue_size: 10
        pre_requisites_queue_size: 5
        data_out_queue_size: 4
      memory_buffer_info:
        freq: 800000000000
        latency: 1
        buffer_queue_size: 5
        alt_buffer_queue_size: 5

operation_info:
  global_freq: 1000000000000

topology:
  instances:
    - name: "Host_0"
      template: "host_trace_template"
    - name: "RC_0"
      template: "rc_hub_template"
    - name: "DIMM_DDR5_0"
      template: "dimm_dram_endpoint_template"

  links:
    - ["Host_0", "RC_0"]
    - ["RC_0", "DIMM_DDR5_0"]

  memory_assign_info:
    - ["Host_0", "DIMM_DDR5_0", "Single", "0"]

dump:
  stats_host_dump: "stats_host.txt"
  stats_tiering_dump: "stats_tiering.txt"
  stats_memory_dump: "stats_memory.txt"
  stats_network_dump: "stats_network.txt"

trace:
  heart_beat_epoch: 1000
  report_epoch: 100000

mmu:
  enabled: false
  page_size: 4096
  page_table_levels: 2
  storage_read_latency: 20000000
  storage_write_latency: 200000000
"""

RE_MEMACC = re.compile(r"Memory Access:\s*([\d.]+)\s*ns")
RE_MEMQ   = re.compile(r"Memory Queue:\s*([\d.]+)\s*ns")


def run_cxlsim(binary: Path, cfg: Path, trace: Path, rundir: Path) -> dict:
    rundir.mkdir(parents=True, exist_ok=True)
    log = rundir / "run.log"
    t0 = time.perf_counter()
    proc = subprocess.run(
        [str(binary), "-c", str(cfg.resolve()), "-t", str(trace.resolve()), "-r", "result.txt"],
        capture_output=True, text=True, cwd=rundir)
    wall = time.perf_counter() - t0
    log.write_text(proc.stdout + proc.stderr)
    ma = RE_MEMACC.search(log.read_text())
    mq = RE_MEMQ.search(log.read_text())
    return {
        "mem_access_ns": float(ma.group(1)) if ma else float("nan"),
        "mem_queue_ns":  float(mq.group(1)) if mq else float("nan"),
        "wall_s": wall,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--binary", default="build/stand-alone/build/CXL_Universal/bin/CXL_Universal", type=Path)
    p.add_argument("--work-dir", default="output/validation/crossval/sweep_mbps", type=Path)
    p.add_argument("-n", "--num-accesses", type=int, default=1000)
    args = p.parse_args()

    binary = args.binary.resolve() if not args.binary.is_absolute() else args.binary
    if not binary.exists():
        raise SystemExit(f"CXL binary not found: {binary}")
    args.work_dir.mkdir(parents=True, exist_ok=True)

    trace_dir = args.work_dir / "traces"
    traces = gen_sync_traces(trace_dir, n=args.num_accesses)
    print(f"generated {len(traces)} sync traces (n={args.num_accesses}, 50 ns spacing)")

    rows: list[dict] = []
    for yaml_rate in YAML_RATES:
        th = theory(yaml_rate)
        cfg_path = args.work_dir / f"cfg_{yaml_rate}.yaml"
        cfg_path.write_text(CFG_TEMPLATE.format(rate=yaml_rate))
        for pat in ["row_hit", "row_miss", "bank_rr"]:
            rundir = args.work_dir / f"runs/rate_{yaml_rate}/{pat}"
            r = run_cxlsim(binary, cfg_path, traces[pat], rundir)
            err_hit  = r["mem_access_ns"] - th["theory_row_hit_ns"]  if pat == "row_hit"  else float("nan")
            err_miss = r["mem_access_ns"] - th["theory_row_miss_ns"] if pat == "row_miss" else float("nan")
            rows.append({
                "yaml_mbps": yaml_rate,
                "internal_mbps": th["internal_rate"],
                "pattern": pat,
                "tCK_ns": th["tCK_ns"],
                "nCL_cyc": th["nCL_cyc"],
                "nRCD_cyc": th["nRCD_cyc"],
                "nRP_cyc": th["nRP_cyc"],
                "measured_mem_access_ns": round(r["mem_access_ns"], 3),
                "theory_row_hit_ns":  th["theory_row_hit_ns"],
                "theory_row_miss_ns": th["theory_row_miss_ns"],
                "err_vs_row_hit_ns":  round(err_hit, 3) if not math.isnan(err_hit) else "",
                "err_vs_row_miss_ns": round(err_miss, 3) if not math.isnan(err_miss) else "",
                "wall_s": round(r["wall_s"], 3),
            })
            print(f"  yaml={yaml_rate:>4}  int={th['internal_rate']:>4}  pat={pat:<9}  measured={r['mem_access_ns']:7.2f} ns  "
                  f"hit_theory={th['theory_row_hit_ns']:.2f}  miss_theory={th['theory_row_miss_ns']:.2f}  "
                  f"wall={r['wall_s']:.2f}s")

    out_csv = args.work_dir / "comparison.csv"
    with out_csv.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nWrote {out_csv}")

    # Summary table
    print("\n=== DDR5 memory access latency vs spec (sync 50 ns spacing) ===")
    print(f"{'yaml':>5} {'int':>5} {'tCK':>6} {'nCL':>4} "
          f"{'meas_hit':>10} {'th_hit':>10} {'err%':>7}   "
          f"{'meas_miss':>10} {'th_miss':>10} {'err%':>7}")
    by_rate = {}
    for r in rows:
        by_rate.setdefault(r["yaml_mbps"], {})[r["pattern"]] = r
    for yaml_rate in YAML_RATES:
        h = by_rate[yaml_rate]["row_hit"]
        m = by_rate[yaml_rate]["row_miss"]
        err_h = 100 * (h["measured_mem_access_ns"] - h["theory_row_hit_ns"]) / h["theory_row_hit_ns"]
        err_m = 100 * (m["measured_mem_access_ns"] - m["theory_row_miss_ns"]) / m["theory_row_miss_ns"]
        print(f"{yaml_rate:>5} {h['internal_mbps']:>5} {h['tCK_ns']:>6.3f} {h['nCL_cyc']:>4} "
              f"{h['measured_mem_access_ns']:>10.2f} {h['theory_row_hit_ns']:>10.2f} {err_h:>+6.2f}%   "
              f"{m['measured_mem_access_ns']:>10.2f} {m['theory_row_miss_ns']:>10.2f} {err_m:>+6.2f}%")


if __name__ == "__main__":
    main()
