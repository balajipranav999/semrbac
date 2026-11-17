# Semantic role miner

The miner lives in [semrbac/miner/](../semrbac/miner/). It shares its functions with the `MM_*` / `UM_*` notebooks in [notebooks/](../notebooks/), so the command line and the notebooks give the same roles. The command line runs the miner from a JSON config and saves the results.

```bash
python -m semrbac.miner --config configs/miner/modified_sbert.json
python -m semrbac.miner --config configs/miner/modified_sbert.json configs/miner/unmodified_sbert.json
```

## Files

| File | Notebook | What it holds |
|---|---|---|
| `common.py` | `MM_sbert.ipynb` | `cluster_permissions` (K-means), `fast_miner`, `create_reconstructed_upa`, `perform_jaccard_mapping`, `calculate_role_cohesion`, `evaluate_cohesion_comparison`; and `load_data()`, the notebooks' Phase 0 cell as a function |
| `modified.py` | `MM_sbert.ipynb` | `compute_cohesion`, `delta_approx_rmp`, `delta_approx_rmp_global`, `semantic_role_miner`, `semantic_role_miner_global` with the modified metric |
| `modified_no_delta.py` | `MM_sbert_experiments.ipynb` | The same functions without a coverage target |
| `unmodified.py` | `UM_sbert.ipynb` | The same functions with the unmodified metric |
| `embeddings/sbert.py`, `glove.py`, `fasttext.py`, `word2vec.py` | `MM_sbert`, `MM_glove`, `MM_fasttext`, `MM_word2vec` | Each notebook's `generate_permission_vectors()` |
| `embeddings/tfidf.py` | | Download-free word-count vectors, for install checks and tests only |
| `embeddings/__init__.py` | | `use(name)` picks which embedding the miner functions call |
| `__init__.py`, `config.py`, `__main__.py` | | Metric switch, settings, command line |

The `UM_glove` / `UM_fasttext` / `UM_word2vec` notebooks differ from `UM_sbert` only in comments, docstrings and type hints, so `unmodified.py` serves all four. [tests/test_notebook_sync.py](../tests/test_notebook_sync.py) checks, character for character, that every function still matches its notebook.

## How it works (as in the notebooks)

Meaning limits which permissions may share a role; user access decides which combinations become roles. Six stages:

1. **Prepare (`load_data`).** UA (user to role) x PA (role to permission) gives the UPA. A user holds a permission if at least one of their roles grants it; holding it through two roles still counts once.
2. **Embed (`generate_permission_vectors`).** Each permission description becomes a Sentence-BERT embedding (`all-MiniLM-L6-v2`). Permissions with a similar purpose get similar embeddings; no user data is used.
3. **Cluster and split (`cluster_permissions`).** K-Means (`random_state=42`) splits the permissions into `NUM_CLUSTERS` groups by meaning. For each cluster the UPA keeps only that cluster's columns; a user left with none is dropped from that sub-UPA. Every user-permission pair lands in exactly one sub-UPA, so no role can mix two clusters.
4. **Candidates (`fast_miner`).** In each sub-UPA: every user's permission set (identical sets count once), plus the non-empty overlap of every two sets, one round. Trying every subset of permissions instead would be far out of reach.
5. **Select (`delta_approx_rmp`).** Pick the best remaining candidate, mark the user-permission pairs it explains, skip candidates that explain nothing new, and repeat until (1 - DELTA) of the pairs are explained.
6. **Strategy:**
   - `standard` (`semantic_role_miner`) runs steps 4-5 inside each cluster and merges the roles; the coverage target is reached in every cluster.
   - `global` (`semantic_role_miner_global`) builds candidates per cluster the same way, pools them and runs step 5 once on the full UPA; one cluster can stay below the target.
7. **Evaluate.** Coverage (`create_reconstructed_upa`: a mined role is given to a user only if the user holds all of it, so nobody gains a permission), closest real role by Jaccard (`perform_jaccard_mapping`), cohesion (`calculate_role_cohesion`: mean cosine over all pairs of a role's permissions, compared with the real roles), plus the extra checks in [evaluate.md](evaluate.md).

**Why Sentence-BERT.** Permission descriptions are sentences. Sentence-BERT reads the whole description and keeps word order; Word2Vec, GloVe and FastText read single words and average them. The word models are kept as configs for comparison.

## Modified vs unmodified metric

| `METRIC` | Picks the candidate with the highest... | Stops when | Notebooks |
|---|---|---|---|
| `unmodified` | number of still-uncovered (user, permission) pairs it covers | (1 - DELTA) coverage reached | `UM_*` |
| `modified` | new pairs covered together with the cohesion of the candidate | (1 - DELTA) coverage reached | `MM_sbert`, `MM_glove`, `MM_fasttext`, `MM_word2vec` |
| `modified_no_delta` | same as `modified` | the best candidate adds 1 pair or fewer (`DELTA` ignored) | `MM_sbert_experiments` |

The weighting is fixed and is not a setting.

The `unmodified` configs still cluster the permissions by meaning first. The fully syntactic method (no clusters, no descriptions) is the **syntactic baseline**, see [baselines.md](baselines.md).

## Settings

Defaults in [semrbac/miner/config.py](../semrbac/miner/config.py) and [configs/miner/base.json](../configs/miner/base.json):

| Key | Default | Notebook equivalent |
|---|---|---|
| `USERS_FILE`, `PERMISSIONS_FILE` | `data/azure/Azure_User_Assignment.csv`, `data/azure/Azure_Permission_Assignment.csv` | the two `pd.read_csv` calls |
| `EMBEDDING` | `sbert` | which notebook: `sbert`, `glove`, `fasttext`, `word2vec` (or `tfidf` for install checks) |
| `METRIC` | `modified` | which notebook: `modified`, `modified_no_delta`, `unmodified` |
| `NUM_CLUSTERS` | `5` | `CHOSEN_K` |
| `DELTA` | `0.1` | `delta` |
| `STRATEGIES` | `["standard", "global"]` | the two runs in the last cell |
| `OUTPUT_DIR` | `outputs/miner` | (the notebooks printed results) |

A config sets only what differs from its parent:

```json
{
  "extends": "base.json",
  "METRIC": "unmodified",
  "EMBEDDING": "glove"
}
```

Keys starting with `_` are comments. A misspelt key or an invalid value stops the run with an error.

## Configs

| Config | Notebook |
|---|---|
| `modified_sbert`, `modified_glove`, `modified_fasttext`, `modified_word2vec` | `MM_sbert`, `MM_glove`, `MM_fasttext`, `MM_word2vec` |
| `unmodified_sbert`, `unmodified_glove`, `unmodified_fasttext`, `unmodified_word2vec` | `UM_sbert`, `UM_glove`, `UM_fasttext`, `UM_word2vec` |
| `modified_sbert_no_delta` | `MM_sbert_experiments` |
| `quickstart_tfidf` | none: install check with the modified metric, no model download |

`MM_sbert_hierarchy.ipynb` runs the same mining as `MM_sbert` (config `modified_sbert`).

## Outputs

```
outputs/miner/<config name>/
├── config.json              every setting used
├── roles_<strategy>.json    the mined roles
├── jaccard_<strategy>.csv   perform_jaccard_mapping: closest real role for each mined role
├── cohesion_<strategy>.csv  cohesion of every mined role
├── metrics.json             all numbers, per strategy, plus ground-truth cohesion
└── summary.csv              one row per strategy
```

## Dependencies

`numpy`, `pandas`, `scipy` and `scikit-learn` are always installed (`pip install -e .`). SBERT and GloVe/FastText/Word2Vec need `pip install -e ".[embeddings]"`; `tfidf` needs nothing extra. As in the notebooks, the gensim models download on first use (about 1.6 GB for Word2Vec).
