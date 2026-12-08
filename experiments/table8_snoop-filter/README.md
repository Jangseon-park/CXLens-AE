# Table VIII — Snoop-filter capacity

k-means and YCSB-C with an unlimited, 128k-line and 64k-line snoop filter, BISnpInv against BISnpData.

## Run

From the artifact root:

```sh
cd experiments/table8_snoop-filter
python3 run.py --check
python3 run.py    # about 2 min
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
