# Figure 9 — Model ablations and simulation speed

(a),(b): per-class against shared credit pool. (c)–(e): wall-clock measurements (simple against bank-level DRAM model; host/device scaling).

## Run

From the artifact root:

```sh
cd experiments/fig9_ablation-scalability
python3 run.py --check
python3 run.py                # (a),(b): about 1 min
python3 run.py --timing       # (c)-(e): about 3 h, Linux only
```

`--timing` measures wall time, one run at a time on one core (`--core`, default 2), on an otherwise idle machine:

| Panel | Runs | Time | Shorter |
|---|---|---|---|
| (c) simple against bank-level DRAM model | 18 configurations × 10 | 45 min | `--timing c --reps-c 1`: 5 min |
| (d),(e) host/device scaling | 17 configurations × 3, and 5 `perf` profiles | 2 h 25 min | `--timing de --reps-de 1 --no-profile`: 45 min |

## Plot

```sh
python3 plot.py                             # latest run
python3 plot.py --results reference_data    # authors' data
```

Runs: `results/<timestamp>/`. Redraws: `plots/<run>-<timestamp>/`.

## Expected results

`run.py` prints `PASS` for every data file. With `--timing` it prints `PASS (events identical …; speed-up …)`: the event counts
equal the authors' and the relative result (speed-up of the simple DRAM model; speed at 1×1 over 64×64) is within 10%.
Seconds depend on the machine; `plot.py` then reports `REDRAWN` / `MEASURED` for panels (c)–(e).
`plot.py` prints `IDENTICAL` or `MATCH` for every item (`REDRAWN` for figures on a machine with other fonts).
On the authors' server (AMD EPYC 9124): simple DRAM model 1.32× faster; 36.8K requests/s at 1×1 and 12.5K at 64×64.
