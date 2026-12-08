# CXLens

Artifact for the paper *CXLens: From System Characterization to Validated Simulation of CXL-based Disaggregated
Memory* (HPCA 2027). It contains the simulator, the experiment inputs, the authors' data, and the scripts that
reproduce the paper's figures and tables.

## Requirements

CXLens is a trace-driven simulator: no CXL hardware and no root access are needed.

| Component | Tested |
|---|---|
| OS | Linux (Ubuntu 22.04) |
| Build | CMake ≥ 3.16 and a C++23 compiler (GCC 12.3) |
| Software | `bash`, `zsh`, `pdftoppm` (poppler), and [`uv`](https://docs.astral.sh/uv/) 0.9 or newer, which installs Python 3.14 and the pinned packages (NumPy, pandas, Matplotlib, PyYAML) |
| Disk | 2 GB |

```sh
git clone --recurse-submodules https://github.com/Jangseon-park/CXLens-AE
cd CXLens-AE
uv sync                                       # Python environment in .venv
source .venv/bin/activate
python3 experiments/build.py                  # About 1 min
```

All later commands assume that this environment is active.

## Quick check

About one minute:

```sh
python3 experiments/quick_check.py
```

It checks every experiment's requirements and redraws every figure and table from the authors' data, printing one
line per command. Every line should be `OK`.

## Running an experiment

Each experiment has its own directory under [experiments/](experiments/), with a README that gives its commands,
run time and expected results. All of them follow the same pattern, shown here for Fig. 6:

```sh
cd experiments/fig6_load-latency
python3 run.py --check                        # Is everything in place?
python3 run.py                                # Simulate; writes results/<timestamp>/
python3 plot.py                               # Draw that run; writes plots/<run>-<timestamp>/
python3 plot.py --results reference_data      # Or draw the authors' data
```

`run.py` prints `PASS (byte-identical)` for every data file that equals the authors' file; the simulation is
deterministic, so a re-run reproduces the data byte for byte. [experiments/README.md](experiments/README.md) has the
details.

## Experiments

All runs together take about 20 minutes, without the wall-clock panels of Fig. 9 and Table VI.

| Experiment | Estimated time |
|---|---|
| [Fig. 1 — Accuracy and speed against other CXL simulators](experiments/fig1_simulator-comparison/) | 1 min |
| [Fig. 5 — DDR5 model against JEDEC timing](experiments/fig5_ddr5-jedec/) | 20 s |
| [Fig. 6 — Load–latency curves and latency breakdown](experiments/fig6_load-latency/) | 1 min |
| [Fig. 7 — Two hosts sharing one multi-headed device](experiments/fig7_multi-host/) | 1 min |
| [Fig. 8 — Memory expander behind a CXL switch](experiments/fig8_switch/) | 30 s |
| [Fig. 9 — Model ablations and simulation speed](experiments/fig9_ablation-scalability/) | (a),(b) 1 min; (c)–(e) 3 h, Linux |
| [Fig. 10 — Cost of back-invalidation](experiments/fig10_back-invalidation/) | 15 s |
| [Table IV — Memory-controller scheduling policy](experiments/table4_scheduling-policy/) | 10 s |
| [Table V — Flit formats across PCIe generations](experiments/table5_flit-format/) | 4 min |
| [Table VI — Vector search and LLM decoding](experiments/table6_applications/) | 7 min to 3 h per cell; 3.5 h in all |
| [Table VII and Sec. V — BISmart on workload traces](experiments/table7_bismart-workloads/) | 5 min |
| [Table VIII — Snoop-filter capacity](experiments/table8_snoop-filter/) | 2 min |
| [Sec. V — Closed-loop completion times](experiments/sec5_closed-loop/) | 10 s |
| [Sec. V — Two, three and four hosts](experiments/sec5_host-count/) | 2 min |

Table VI needs the application traces (10.5 GiB, Zenodo; see its README). Fig. 9 (c)–(e) measure wall time and
depend on the machine. The curves of the other simulators in Fig. 1 and all hardware measurements are archived data.

## License

The code and data in this repository are released under the [MIT License](LICENSE).
