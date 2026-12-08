# Sec. V — Two, three and four hosts

One four-thread YCSB-A capture folded onto two, three and four hosts, under the three snoop schemes.

## Run

From the artifact root:

```sh
cd experiments/sec5_host-count
python3 run.py --check
python3 run.py    # about 2 min
```

Runs: `results/<timestamp>/`. Redraws: `plots/<run>-<timestamp>/`.

## Expected results

`run.py` prints `PASS` for every data file.
BISnpData adds about 43% snoops and 23–26% write latency at every host count; BISmart stays within 2%.
