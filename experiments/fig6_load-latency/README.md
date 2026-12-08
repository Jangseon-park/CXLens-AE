# Figure 6 — Load–latency curves and latency breakdown of two CXL memory expanders

(a)–(j): two devices, five traffic patterns, 1–15 threads, against the measured curves. (k),(l): latency breakdown at saturation for four flit-packing configurations.

## Run

From the artifact root:

```sh
cd experiments/fig6_load-latency
python3 run.py --check
python3 run.py    # about 1 min
```

## Plot

```sh
python3 plot.py                             # latest run
python3 plot.py --results reference_data    # authors' data
```

Runs: `results/<timestamp>/`. Redraws: `plots/<run>-<timestamp>/`.

## Expected results

`run.py` prints `PASS` for every data file.
`plot.py` prints `IDENTICAL` or `MATCH` for every item (`REDRAWN` for figures on a machine with other fonts).
Idle latency 239.6 ns (measured 239) and 284.3 ns (measured 284).
