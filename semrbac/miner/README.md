# Semantic role miner

The semantic role miner combines the meaning of permissions with user access data. Permission descriptions are embedded and clustered, so only permissions from the same area of access may share a role; FastMiner and δ-Approx then decide, from the user-permission data, which combinations become roles.

The functions in this folder are identical to those in the original experiment notebooks ([legacy/Semantic_RBAC_Project/notebooks/](../../legacy/Semantic_RBAC_Project/notebooks/)), so the command line reproduces the notebook results. Each run has a name and writes its results to its own folder.

```bash
python -m semrbac.miner                                        # modified_sbert, the paper's setting
python -m semrbac.miner --run modified_sbert modified_glove
python -m semrbac.miner --list                                 # every run, with a one-line description
```

The unmodified (coverage-only) metric, the baseline the miner is compared with, is in [semrbac/baselines/](../baselines/README.md): `python -m semrbac.baselines --run unmodified_sbert`.

## Files

| File | Contents |
|---|---|
| `common.py` | `load_data()`, `cluster_permissions` (K-means), `fast_miner`, `create_reconstructed_upa`, `perform_jaccard_mapping`, `calculate_role_cohesion`, `evaluate_cohesion_comparison` |
| `modified.py` | `compute_cohesion`, `delta_approx_rmp`, `delta_approx_rmp_global`, `semantic_role_miner`, `semantic_role_miner_global` with the modified metric |
| `modified_no_delta.py` | The same functions without a coverage target |
| `embeddings/sbert.py`, `glove.py`, `fasttext.py`, `word2vec.py` | `generate_permission_vectors()` for each embedding model |
| `embeddings/tfidf.py` | Download-free word-count vectors, for install checks and tests only |
| `embeddings/__init__.py` | `use(name)` picks which embedding the miner functions call |
| `__init__.py`, `config.py`, `__main__.py` | Metric switch (`METRIC` -> file with the selection functions), settings and their defaults, command line |

The unmodified metric's selection functions are in [semrbac/baselines/unmodified.py](../baselines/unmodified.py); the miner's `METRIC = unmodified` loads them from there. [tests/test_notebook_sync.py](../../tests/test_notebook_sync.py) checks that every function still matches the original experiment code.

## Method

Meaning limits the permissions that may share a role; user access decides the combinations that become roles. The steps:

1. **Prepare (`load_data`).** UA (user to role) x PA (role to permission) gives the UPA. A user holds a permission if at least one of their roles grants it; holding it through two roles still counts once.
2. **Embed (`generate_permission_vectors`).** Each permission description becomes a Sentence-BERT embedding (`all-MiniLM-L6-v2`). Permissions with a similar purpose get similar embeddings; no user data is used.
3. **Cluster and split (`cluster_permissions`).** K-Means (`random_state=42`) splits the permissions into `NUM_CLUSTERS` groups by meaning. For each cluster the UPA keeps only that cluster's columns; a user left with none is dropped from that sub-UPA. Every user-permission pair lands in exactly one sub-UPA, so no role can mix two clusters.
4. **Candidates (`fast_miner`).** In each sub-UPA: every user's permission set (identical sets count once), plus the non-empty overlap of every two sets, one round. Trying every subset of permissions instead would be far out of reach.
5. **Select (`delta_approx_rmp`).** Pick the best remaining candidate, mark the user-permission pairs it explains, skip candidates that explain nothing new, and repeat until (1 - DELTA) of the pairs are explained.
6. **Strategy:**
   - `standard` (`semantic_role_miner`) runs steps 4-5 inside each cluster and merges the roles; the coverage target is reached in every cluster.
   - `global` (`semantic_role_miner_global`) builds candidates per cluster the same way, pools them and runs step 5 once on the full UPA; one cluster can stay below the target.
7. **Evaluate.** Coverage (`create_reconstructed_upa`: a mined role is given to a user only if the user holds all of it), closest ground-truth role by Jaccard (`perform_jaccard_mapping`), cohesion (`calculate_role_cohesion`: mean cosine over all pairs of a role's permissions, compared with the ground-truth roles), plus the sanity checks in [semrbac/evaluate/](../evaluate/README.md).

**Choice of Sentence-BERT.** Permission descriptions are sentences. Sentence-BERT reads the whole description and keeps word order; Word2Vec, GloVe and FastText read single words and average them. The word models are kept as runs for comparison.

## Modified vs unmodified metric

| `METRIC` | Picks the candidate with the highest... | Stopping rule |
|---|---|---|
| `unmodified` | number of still-uncovered (user, permission) pairs it covers | (1 - DELTA) coverage reached |
| `modified` | new pairs covered together with the cohesion of the candidate | (1 - DELTA) coverage reached |
| `modified_no_delta` | same as `modified` | the best candidate adds 1 pair or fewer (`DELTA` ignored) |

The weighting is fixed and is not a setting.

**Baselines.** The modified metric is compared with the `unmodified` (coverage-only) metric, for each embedding and for both the Standard and Global miner, and with two LLM baselines. All of them, with their runs, are in [semrbac/baselines/](../baselines/README.md). The `unmodified` runs still cluster the permissions by meaning first. All roles are compared with the ground truth, Azure's own roles (Jaccard mapping and ground-truth cohesion).

## Settings

Defaults in the `Config` class of [config.py](config.py):

| Key | Default | Meaning |
|---|---|---|
| `USERS_FILE`, `PERMISSIONS_FILE` | `data/azure/Azure_User_Assignment.csv`, `data/azure/Azure_Permission_Assignment.csv` | user-role and role-permission CSVs (the role-permission file is also the ground truth) |
| `EMBEDDING` | `sbert` | `sbert`, `glove`, `fasttext`, `word2vec` (or `tfidf` for install checks) |
| `METRIC` | `modified` | `modified`, `modified_no_delta`, `unmodified` |
| `NUM_CLUSTERS` | `5` | number of K-Means clusters |
| `DELTA` | `0.1` | share of user-permission pairs that may stay uncovered |
| `STRATEGIES` | `["standard", "global"]` | which miners to run |
| `OUTPUT_DIR` | `outputs/miner` | output folder |

## Runs

The runs of the paper are in [configs/miner.json](../../configs/miner.json). Each run has a one-line `about` and sets `METRIC` and `EMBEDDING`; every other setting keeps its default from [config.py](config.py).

```json
{
  "modified_sbert": {"about": "...", "METRIC": "modified", "EMBEDDING": "sbert"},
  "modified_glove": {"about": "...", "METRIC": "modified", "EMBEDDING": "glove"},
  ...
}
```

| Run | Contents |
|---|---|
| `modified_sbert` (default), `modified_glove`, `modified_fasttext`, `modified_word2vec` | modified metric, one per embedding |
| `modified_sbert_no_delta` | modified metric without a coverage target |
| `quickstart_tfidf` | install check with the modified metric, no model download |

The `unmodified_*` runs are in [configs/baselines.json](../../configs/baselines.json).

To try another setting (for example `"NUM_CLUSTERS": 7`), add a run to `configs/miner.json`. A misspelt setting name or an invalid value stops the run with an error. Each run saves every setting it used as `config.json` next to its results.

## Outputs

```
outputs/miner/<run name>/
├── config.json              every setting used
├── roles_<strategy>.json    the mined roles
├── jaccard_<strategy>.csv   perform_jaccard_mapping: closest ground-truth role for each mined role
├── cohesion_<strategy>.csv  cohesion of every mined role
├── metrics.json             all numbers, per strategy, plus ground-truth cohesion
└── summary.csv              one row per strategy
```

## Dependencies

`numpy`, `pandas`, `scipy` and `scikit-learn` are always installed (`pip install -e .`). SBERT and GloVe/FastText/Word2Vec need `pip install -e ".[embeddings]"`; `tfidf` needs nothing extra. As in the notebooks, the gensim models download on first use (about 1.6 GB for Word2Vec).
