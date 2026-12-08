# Sec. V — Closed-loop completion times

YCSB-A and k-means with each operation issued only after the previous one completes, under the three snoop schemes.

## Run

From the artifact root:

```sh
cd experiments/sec5_closed-loop
python3 run.py --check
python3 run.py    # about 10 s
```

Runs: `results/<timestamp>/`. Redraws: `plots/<run>-<timestamp>/`.

## Expected results

`run.py` prints `PASS` for every data file.
YCSB-A: BISnpData +5.6%, BISmart −0.1% against BISnpInv; k-means: −0.9% for both.
