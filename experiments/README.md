# Notes for all experiments

The [top-level README](../README.md) lists the experiments and their run times; each experiment's own README gives
its commands and expected results.

## Commands and directories

| Command | Purpose |
|---|---|
| `python3 experiments/build.py` | Builds the simulator and the design-test binary once. |
| `python3 run.py --check` | Lists what the experiment needs and whether it is there. Runs nothing. |
| `python3 run.py` | Simulates and writes runs, logs and data files to a new `results/<timestamp>/`. `--jobs N` sets the number of parallel runs (default 6). |
| `python3 plot.py` | Redraws the figure or table from the latest run into a new `plots/<run>-<timestamp>/`. |
| `python3 plot.py --results reference_data` | Redraws from the authors' data instead. |

Nothing is overwritten: each run and each redraw gets its own directory.

## How results are compared

`run.py` compares each data file with the authors' file in `reference/data/`:

| Verdict | Meaning |
|---|---|
| `PASS (byte-identical)` | The file equals the authors' file. |
| `PASS (compare_data … --ignore wall_s)` | Equal except the wall-clock column. |
| `FAIL` | Different. |

`plot.py` compares what it drew with the paper (`reference/figures/`, `tables/`, `values/`):

| Verdict | Meaning |
|---|---|
| `IDENTICAL`, `NEAR` | Figure: same pixels, or fewer than 0.05% differ. |
| `REDRAWN` | Figure drawn with another Matplotlib release or other fonts than the paper's (Times New Roman), or from this machine's wall-clock results, so pixels are not compared. Not a failure. |
| `MATCH` | Table numbers, or the values drawn in a figure, are equal. |
| `MEASURED` | Values measured on this machine (wall time); not compared with the authors' numbers. |
| `DIFF`, `MISMATCH` | Different. |

## Notes

- Simulation results are deterministic and do not depend on the machine. Wall-clock results (Fig. 1 (b),
  Fig. 9 (c)–(e)) do.
- The simulator reports bandwidth in GB/s; the paper uses GiB/s. The plot scripts convert.
- Workload traces in `traces/` are compressed and unpacked on first use.
