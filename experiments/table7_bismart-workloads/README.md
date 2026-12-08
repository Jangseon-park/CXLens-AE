# Table VII and Sec. V — BISmart on workload traces

Four workloads under BISnpInv, BISnpData and BISmart (Table VII), plus the robustness variants and the execution-time projection of Sec. V. 48 runs.

## Run

From the artifact root:

```sh
cd experiments/table7_bismart-workloads
python3 run.py --check
python3 run.py    # about 5 min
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
