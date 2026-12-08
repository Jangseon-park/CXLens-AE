# Figure 8 — Memory expander behind a CXL switch

Thread sweep for write-only and read-only traffic, read-ratio sweep, and two hosts contending through the switch.

## Run

From the artifact root:

```sh
cd experiments/fig8_switch
python3 run.py --check
python3 run.py    # about 30 s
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
Average throughput / latency error 1.4 / 9.6% (write), 4.9 / 6.3% (mixed), 12.4 / 8.6% (read).
