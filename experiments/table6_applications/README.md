# Table VI — Vector search and LLM decoding

Milvus (HNSW, IVF-FLAT) and llama.cpp (OLMoE, Phi-3) traces with eight hosts, on both devices.

## Run

The application traces (10.5 GiB compressed) are archived on Zenodo, one archive per workload
(`cxlens-table6-traces-<workload>.tar`): https://doi.org/10.5281/zenodo.24969518. Unpack them in one folder (`tar -xf <archive>`),
so that `<folder>/batch_t8/<workload>/` exists. From the artifact root:

```sh
cd experiments/table6_applications
python3 run.py --check --traces <folder>
python3 run.py --traces <folder> --cells milvus_hnsw    # 2 cells, about 7 min
python3 run.py --traces <folder>                         # all 8 cells, about 3.5 h
```

A cell is one workload on one device with eight hosts. Two cells run at a time (`--parallel`).

| Workload | Time per cell | Memory per cell |
|---|---|---|
| `milvus_hnsw` | 7 min | 2 GB |
| `milvus_ivf_flat` | 50 min | 6 GB |
| `llama_decode_olmoe1b7b_c8` | 50 min | 4 GB |
| `llama_decode_phi3_c8` | 3 h | 11 GB |

## Plot

```sh
python3 plot.py                             # latest run
python3 plot.py --results reference_data    # authors' data
```

Runs: `results/<timestamp>/`. Redraws: `plots/<run>-<timestamp>/`.

## Expected results

`run.py` prints `PASS (8 host rows identical; …)` for every cell.
`plot.py` prints `IDENTICAL` or `MATCH` for every item (`REDRAWN` for figures on a machine with other fonts).
Simulated throughput within 9% of the measured values.
