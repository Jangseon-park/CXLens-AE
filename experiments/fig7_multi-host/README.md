# Figure 7 — Two hosts sharing one multi-headed device

Three multi-headed devices: Host 0 at a fixed load while Host 1 adds threads.

## Run

From the artifact root:

```sh
cd experiments/fig7_multi-host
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
Average throughput error 3.3 / 3.0% (device A), 3.2 / 3.7% (device B), 5.2 / 6.0% (device C).
