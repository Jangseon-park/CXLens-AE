# Figure 5 — DDR5 model against JEDEC timing

DDR5 DIMM model at 14 speed grades: latency of three access patterns and peak throughput against the values derived from the JEDEC timing parameters.

## Run

From the artifact root:

```sh
cd experiments/fig5_ddr5-jedec
python3 run.py --check
python3 run.py    # about 20 s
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
Row-miss latency within 0.53% of theory, row-hit within 2.85%, throughput within 1.4% on average (3.5% at most).
