#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Fig. 5, right axis: peak DIMM throughput at 14 DDR5 speeds vs. the JEDEC peak (yaml Mbps x 64 bit / 8).

Same steps as the original sweep (src/script/run_artifacts.py run_partial_1d ... -b 100): for each speed set Mbps in
the config, generate the saturating pointer-chasing trace, run the simulator, read 'Average bandwidth'.

usage: fig5_throughput.py <simulator binary> <output dir>
writes <output dir>/throughput_vs_spec.csv (and one run folder per speed)
"""
import contextlib, re, shutil, subprocess, sys
from pathlib import Path

AE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AE.parents[1] / "simulator"))
from input.trace.pointer_chasing_unified_generator import generate_pointer_chasing_traces  # noqa: E402

BASE = AE / "../fig5_ddr5-jedec/inputs/fig5_ddr5/config_test_dimm_ddr5_open_page.yaml"
RATES = [3600, 4000, 4400, 4800, 5200, 5600, 6000, 6400, 6800, 7200, 7600, 8000, 8400, 8800]  # yaml Mbps
TARGET_GIB = 100.0  # offered load, far above any peak


def main() -> int:
    binary, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    base = BASE.read_text()
    rows = []
    for rate in RATES:
        run = out / f"Mbps.{rate}"
        shutil.rmtree(run, ignore_errors=True)
        run.mkdir(parents=True)
        cfg_text, n = re.subn(r"(?m)^(\s*Mbps:\s*)\d+", rf"\g<1>{rate}", base)
        assert n == 1, "expected exactly one Mbps line in the base config"
        cfg = run / "config.yaml"
        cfg.write_text(cfg_text)
        with open(run / "trace_gen.log", "w") as log, contextlib.redirect_stdout(log):
            generate_pointer_chasing_traces(config_path=str(cfg), output_dir=str(run / "trace"), target_bw_gib_list=[TARGET_GIB],
                                            stride_size=None, access_order=0, trace_mode="load", seed=42, repeat=1,
                                            max_cmds=100000, host_index=None, sequential_block_size=16384, debug=False)
        (trace,) = sorted((run / "trace").glob("*.txt"))
        result = run / "bandwidth_100GiB.txt"
        p = subprocess.run([str(binary), "--config", str(cfg), "--trace", str(trace), "-r", str(result)],
                           capture_output=True, text=True, cwd=run)
        (run / "run.log").write_text(p.stdout + p.stderr)
        m = re.search(r"Average bandwidth: ([0-9.]+)GiB/s", result.read_text(errors="replace")) if result.exists() else None
        if p.returncode or not m:
            print(f"Mbps {rate}: simulator failed (rc={p.returncode}), see {run}/run.log")
            return 1
        shutil.rmtree(run / "trace")
        bw = m.group(1)
        theory = round(rate * 64 / 8 * 1e6 / 1024**3, 3)
        rows.append(f"{rate},{rate - 400},{theory},{bw},{round(float(bw) / theory, 4)},{round((float(bw) - theory) / theory * 100, 2)}")
        print(f"Mbps {rate}: {bw} GiB/s (JEDEC peak {theory})")
    (out / "throughput_vs_spec.csv").write_text("yaml_mbps,internal_mbps,theory_peak_gib_s,measured_gib_s,efficiency,err_pct\n" + "\n".join(rows) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
