# Figure 1 — Accuracy and speed against other CXL simulators

(a) Bandwidth–latency curves and (b) simulation speed of CXLens next to other CXL simulators. The CXLens results are re-run; the other simulators and the measured devices are archived data.

## Run

From the artifact root:

```sh
cd experiments/fig1_simulator-comparison
python3 run.py --check
python3 run.py    # about 1 min; builds `simulator-fig1/` on first use
```

## Plot

```sh
python3 plot.py                             # latest run
python3 plot.py --results reference_data    # authors' data
```

Runs: `results/<timestamp>/`. Redraws: `plots/<run>-<timestamp>/`.

## Expected results

- (a) uses the calibration snapshot in `simulator-fig1/` (tag `hpca27-fig1`). The two curves are identical to the authors'.
- (b) Bandwidth and latency are identical. The wall time depends on the machine: on the authors' server (AMD EPYC 9124) it is
  0.0203 s per 1K requests, 175× faster than TSim4CXL.
- `plot.py` on a run reports `REDRAWN`, because the figure then shows this machine's results.

## CXLens inside gem5 (optional)

The bar "CXLens (gem5)" of panel (b) times CXLens as the memory device of gem5. `run_gem5.py` clones gem5 v25.0.0.0,
applies `inputs/fig1b_gem5/gem5-cxlens.patch` (21 files: the CXLens memory object, its build rules and a
traffic-generator setup), builds gem5 with `../../simulator`, and runs the read sweep. It needs SCons and the build
dependencies of gem5, about 10 GB of disk, and 10 to 60 minutes for the build.

```sh
python3 run_gem5.py --check
python3 run_gem5.py                 # clone, patch, build, six loads; --gem5-dir <dir> builds elsewhere
```

It prints `PASS` when the request counts and bandwidths of the six loads agree with the authors' rows; latency and wall
time are printed next to the authors' values. The wall time, and with it the height of the bar, depends on the
hardware: on the authors' server (AMD EPYC 9124) the sweep takes 0.45 s per 1K requests at 1 GiB/s, 8× faster than
TSim4CXL.

## Other simulators

The curves and bars of the other simulators are archived results (`reference/data/fig1_simulator_comparison/`), measured
on the authors' server with the same traffic-generator sweep:

| Simulator | Source |
|---|---|
| SimCXL (Cohet, CXL-DMSim) | https://github.com/TianheMICALab/SimCXL at `edddc20`, with a traffic-generator configuration |
| vCXLGen | https://github.com/TUM-DSE/vCXLGen at `0c5c6d8e`, with a traffic-generator setup script |
| gem5-CXL | https://github.com/SlugLab/gem5-CXL, with a traffic-generator configuration and build fixes for GCC 12 |
| TSim4CXL | the number reported in its paper (3.55 s per 1K requests) |
