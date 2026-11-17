# notebooks/

| Notebook | What it is |
|---|---|
| [quickstart.ipynb](quickstart.ipynb) | Tour of everything: check the data, mine roles, compare with baselines, score roles. Uses a download-free vectoriser instead of Sentence-BERT so it runs anywhere in minutes (an install check, not the paper's setting). Runs in Colab. |
| [ModifiedMetrics/](ModifiedMetrics/) | `MM_*` notebooks: semantic miner with the **modified** metric |
| [UnmodifiedMetrics/](UnmodifiedMetrics/) | `UM_*` notebooks: semantic miner with the **unmodified** metric |

## The experiment notebooks

These notebooks read the data from `../../data/azure/`, and `MM_sbert_hierarchy` writes to `../../outputs/notebooks`. Open one from its folder and run it top to bottom. They write `test.csv` and `upa.csv` next to themselves (git-ignored).

The same functions are in the `semrbac` package (`semrbac/miner/`), so you can run every notebook from the command line with a config:

| Notebook | Config | Same code in |
|---|---|---|
| `ModifiedMetrics/MM_sbert.ipynb` | `configs/miner/modified_sbert.json` | `modified.py`, `common.py`, `embeddings/sbert.py` |
| `ModifiedMetrics/MM_glove.ipynb` | `configs/miner/modified_glove.json` | `modified.py`, `embeddings/glove.py` |
| `ModifiedMetrics/MM_fasttext.ipynb` | `configs/miner/modified_fasttext.json` | `modified.py`, `embeddings/fasttext.py` |
| `ModifiedMetrics/MM_word2vec.ipynb` | `configs/miner/modified_word2vec.json` | `modified.py`, `embeddings/word2vec.py` |
| `ModifiedMetrics/MM_sbert_experiments.ipynb` | `configs/miner/modified_sbert_no_delta.json` | `modified_no_delta.py` |
| `ModifiedMetrics/MM_sbert_hierarchy.ipynb` | `configs/miner/modified_sbert.json` (mining part) | `modified.py` |
| `UnmodifiedMetrics/UM_sbert.ipynb` | `configs/miner/unmodified_sbert.json` | `unmodified.py`, `embeddings/sbert.py` |
| `UnmodifiedMetrics/UM_glove.ipynb` | `configs/miner/unmodified_glove.json` | `unmodified.py`, `embeddings/glove.py` |
| `UnmodifiedMetrics/UM_fasttext.ipynb` | `configs/miner/unmodified_fasttext.json` | `unmodified.py`, `embeddings/fasttext.py` |
| `UnmodifiedMetrics/UM_word2vec.ipynb` | `configs/miner/unmodified_word2vec.json` | `unmodified.py`, `embeddings/word2vec.py` |

All use the Azure data and the same settings as their configs.

## Modified vs unmodified, in one sentence each

- **Unmodified:** pick the next role by how many uncovered (user, permission) pairs it covers. Coverage only.
- **Modified:** pick it by 0.5 x coverage gain + 0.5 x cohesion, so roles whose permissions mean similar things are preferred.

Both cluster the permissions by meaning first (Sentence-BERT, or one of the word models used for comparison). More in [docs/miner.md](../docs/miner.md#modified-vs-unmodified-metric).
