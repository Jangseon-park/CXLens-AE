# Table V — 68 B and 256 B flit formats across PCIe generations

96 runs: four PCIe generations, both flit formats, MDH / rollover on and off, read and write.

## Run

From the artifact root:

```sh
cd experiments/table5_flit-format
python3 run.py --check
python3 run.py    # about 4 min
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
