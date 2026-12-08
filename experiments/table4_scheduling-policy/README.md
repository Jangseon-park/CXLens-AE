# Table IV — Memory-controller scheduling policy

Mixed read/write bandwidth and S2M flit slot utilization of two devices under FR-FCFS, watermark and count-based scheduling.

## Run

From the artifact root:

```sh
cd experiments/table4_scheduling-policy
python3 run.py --check
python3 run.py    # about 10 s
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
