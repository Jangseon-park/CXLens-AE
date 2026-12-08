# Figure 10 — Cost of back-invalidation

(a) Latency of the owner's re-read after BISnpInv and BISnpData as background load grows; (b) latency of an unrelated host at the knee and at saturation onset.

## Run

From the artifact root:

```sh
cd experiments/fig10_back-invalidation
python3 run.py --check
python3 run.py    # about 15 s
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
(a) 234 ns idle to about 2,970 ns under contention; (b) +300% at saturation onset, +11% at the knee.
