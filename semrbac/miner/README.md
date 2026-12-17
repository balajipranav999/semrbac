# Semantic role miner

The semantic role miner combines the meaning of permissions with user access data. Permission descriptions are embedded and clustered, so only permissions from the same area of access may share a role; FastMiner and δ-Approx then decide, from the user-permission data, which combinations become roles.

This folder holds the miner with all three selection metrics (the proposed **modified** metric, the same metric **without a coverage target**, and the **unmodified** coverage-only baseline) and all four embedding models. The functions are identical to those in the original experiment notebooks ([legacy/Semantic_RBAC_Project/notebooks/](../../legacy/Semantic_RBAC_Project/notebooks/)), so the command line reproduces the notebook results. The other baselines, LLM and LLM-with-UPA, are in [semrbac/baselines/](../baselines/README.md).

```bash
python -m semrbac.miner                     # modified_sbert, the paper's setting
python -m semrbac.miner --list              # every run, with a one-line description
python -m semrbac.miner --run all           # every run in configs/miner.json

# modified metric (proposed), one run per embedding
python -m semrbac.miner --run modified_sbert modified_glove modified_fasttext modified_word2vec

# unmodified metric (baseline), one run per embedding
python -m semrbac.miner --run unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec

# modified metric without a coverage target
python -m semrbac.miner --run modified_sbert_no_delta
```

Set `PYTHONHASHSEED=0` first to get the same roles every time: the miner walks through Python sets, whose order changes between runs.

## Files

| File | Contents | Notebook |
|---|---|---|
| `common.py` | `load_data()`, `cluster_permissions` (K-means), `fast_miner`, `create_reconstructed_upa`, `perform_jaccard_mapping`, `calculate_role_cohesion`, `evaluate_cohesion_comparison` | all |
| `modified.py` | Metric 1, **modified** (proposed): `compute_cohesion`, `delta_approx_rmp`, `delta_approx_rmp_global`, `semantic_role_miner`, `semantic_role_miner_global` | `MM_sbert`, `MM_glove`, `MM_fasttext`, `MM_word2vec` |
| `modified_no_delta.py` | Metric 2, **modified without a coverage target**: the same functions, with no `delta` argument | `MM_sbert_experiments` |
| `unmodified.py` | Metric 3, **unmodified** (baseline, coverage only): `delta_approx_rmp`, `delta_approx_rmp_global`, `semantic_role_miner`, `semantic_role_miner_global` | `UM_sbert`, `UM_glove`, `UM_fasttext`, `UM_word2vec` |
| `embeddings/sbert.py`, `glove.py`, `fasttext.py`, `word2vec.py` | `generate_permission_vectors()` for each embedding model | the matching notebook |
| `embeddings/__init__.py` | `use(name)` picks which embedding the miner functions call | |
| `__init__.py` | `METRICS`: `METRIC` setting -> the file with that metric's selection functions | |
| `config.py` | `Config`: every setting and its default; the runs from [configs/miner.json](../../configs/miner.json) | |
| `__main__.py` | Command line: runs the miner, scores the roles, saves the results | |

[tests/test_miner_notebook_sync.py](../../tests/test_miner_notebook_sync.py) checks, character for character, that every function still matches the notebook code.

## Method

Meaning limits the permissions that may share a role; user access decides the combinations that become roles. Steps 1-4 and 7 are the same for every metric and every embedding; only step 5 depends on the metric, and only step 2 on the embedding.

1. **Prepare (`load_data`).** UA (user to role) x PA (role to permission) gives the UPA. A user holds a permission if at least one of their roles grants it; holding it through two roles still counts once. Azure: 671 users, 528 permissions, 35,505 user-permission pairs.
2. **Embed (`generate_permission_vectors`).** Each permission description becomes a vector with the chosen embedding (see [Embedding models](#embedding-models)). Permissions with a similar purpose get similar vectors; no user data is used.
3. **Cluster and split (`cluster_permissions`).** K-Means (`random_state=42`) splits the permissions into `NUM_CLUSTERS` (5) groups by meaning. For each cluster the UPA keeps only that cluster's columns; a user left with none is dropped from that sub-UPA. Every user-permission pair lands in exactly one sub-UPA, so no role can mix two clusters.
4. **Candidates (`fast_miner`).** In each sub-UPA: every user's permission set (identical sets count once), plus the non-empty overlap of every two sets, one round. Trying every subset of permissions instead would be far out of reach.
5. **Select (`delta_approx_rmp`).** Pick the best remaining candidate by the metric's score, mark the user-permission pairs it explains (a user gets a role only if they hold all of it), and repeat until the metric's stopping rule. See [The three metrics](#the-three-metrics).
6. **Strategy:**
   - `standard` (`semantic_role_miner`) runs steps 4-5 inside each cluster and merges the roles; the coverage target is reached in every cluster.
   - `global` (`semantic_role_miner_global`) builds candidates per cluster the same way, pools them and runs step 5 once on the full UPA; one cluster can stay below the target.
   - `noclust` (`noclust.py`, `semantic_role_miner_noclust`) skips K-Means: candidates come from FastMiner on the full UPA, so a candidate can mix permissions that K-Means would split, and step 5 runs once as in `global`. Runs `modified_sbert_noclust`, `modified_word2vec_noclust`, `modified_glove_noclust`, `modified_fasttext_noclust` and `unmodified_sbert_noclust`.
7. **Evaluate** ([semrbac/evaluate/](../evaluate/README.md)). Coverage (`create_reconstructed_upa`), closest ground-truth role by Jaccard (`perform_jaccard_mapping`), cohesion (`calculate_role_cohesion`: mean cosine over all pairs of a role's permissions, with the same embedding), the same cohesion for Azure's own roles as a reference, and sanity checks (single-permission roles, roles nobody holds).

## The three metrics

The metric decides which candidate is picked in step 5 and when picking stops. It is set by `METRIC`.

| | `modified` (proposed) | `modified_no_delta` | `unmodified` (baseline) |
|---|---|---|---|
| File | `modified.py` | `modified_no_delta.py` | `unmodified.py` |
| Score of a candidate | $0.5 \cdot \frac{\text{new pairs covered}}{\text{pairs still uncovered}} + 0.5 \cdot \text{cohesion}$ | same as `modified` | number of new pairs covered |
| Uses meaning when picking | yes (cohesion) | yes (cohesion) | no; meaning only shapes the clusters |
| Candidates skipped | those covering no new pair | those covering no new pair | those covering no new pair |
| Stops when | (1 - `DELTA`) of the pairs are covered, or no candidate adds a pair | the best candidate adds 1 pair or fewer (`DELTA` is ignored) | (1 - `DELTA`) of the pairs are covered, or no candidate adds a pair |
| Runs | `modified_sbert`, `modified_glove`, `modified_fasttext`, `modified_word2vec` | `modified_sbert_no_delta` | `unmodified_sbert`, `unmodified_glove`, `unmodified_fasttext`, `unmodified_word2vec` |

### Metric 1: modified (proposed)

Each step scores every remaining candidate on two things at once: the share of the still-uncovered access it explains (normalised by the pairs left, so it falls as coverage grows) and the relatedness of its permissions in meaning (cohesion, from the embedding). The weighting α = 0.5 is fixed in the notebook code and is not a setting. As coverage grows, the coverage term shrinks and cohesion counts for more, so late picks favour small, focused roles. With the 90% target (`DELTA = 0.1`) the miner stops once 90% of the pairs are explained.

### Metric 2: modified without a coverage target

The same score, but no 90% target: selection goes on until the best candidate explains at most one more pair. This shows the cost and gain of the coverage target: almost every pair gets covered, with more roles that match Azure's roles more closely, but less cohesive ones. Only the Sentence-BERT run exists, as in the notebooks (`MM_sbert_experiments`).

### Metric 3: unmodified (baseline)

The selection rule of the original role-mining method, kept as the baseline. Candidates are sorted by area (size x number of users holding them) and each step picks the one covering the most still-uncovered pairs, until (1 - `DELTA`) coverage. Cohesion is not used. Everything else, including the clustering by meaning, is the same as for metric 1, so comparing the two shows the effect of cohesion alone.

## Embedding models

Set by `EMBEDDING`. Each run uses the same embedding for clustering (step 3), for the cohesion term of the modified metric (step 5) and for scoring cohesion (step 7), so cohesion numbers are comparable only within one embedding.

| `EMBEDDING` | Model | Description to vector | Size | Notebook |
|---|---|---|---|---|
| `sbert` (default) | Sentence-BERT `all-MiniLM-L6-v2` | reads the whole sentence, keeps word order | 384 | `MM_sbert`, `UM_sbert` |
| `glove` | `glove-wiki-gigaword-100` (gensim) | lower-case, strip punctuation, mean of the known word vectors | 100 | `MM_glove`, `UM_glove` |
| `fasttext` | `fasttext-wiki-news-subwords-300` (gensim) | as GloVe; unknown words are built from sub-word pieces | 300 | `MM_fasttext`, `UM_fasttext` |
| `word2vec` | `word2vec-google-news-300` (gensim, about 1.6 GB) | as GloVe | 300 | `MM_word2vec`, `UM_word2vec` |

**Choice of Sentence-BERT.** Permission descriptions are sentences. Sentence-BERT reads the whole description and keeps word order; Word2Vec, GloVe and FastText read single words and average them. The word models are kept as runs for comparison.

## Runs

The runs of the paper are in [configs/miner.json](../../configs/miner.json). Each run has a one-line `about` and sets `METRIC` and `EMBEDDING`; every other setting keeps its default from [config.py](config.py).

| Run | `METRIC` | `EMBEDDING` |
|---|---|---|
| `modified_sbert` (default) | `modified` | `sbert` |
| `modified_glove` | `modified` | `glove` |
| `modified_fasttext` | `modified` | `fasttext` |
| `modified_word2vec` | `modified` | `word2vec` |
| `unmodified_sbert` | `unmodified` | `sbert` |
| `unmodified_glove` | `unmodified` | `glove` |
| `unmodified_fasttext` | `unmodified` | `fasttext` |
| `unmodified_word2vec` | `unmodified` | `word2vec` |
| `modified_sbert_no_delta` | `modified_no_delta` | `sbert` |

To try another setting (for example `"NUM_CLUSTERS": 7`), add a run to `configs/miner.json`. A misspelt setting name or an invalid value stops the run with an error. Each run saves every setting it used as `config.json` next to its results.

## Settings

Defaults in the `Config` class of [config.py](config.py):

| Key | Default | Meaning |
|---|---|---|
| `USERS_FILE`, `PERMISSIONS_FILE` | `data/azure/Azure_User_Assignment.csv`, `data/azure/Azure_Permission_Assignment.csv` | user-role and role-permission CSVs (the role-permission file is also the ground truth; the Azure user file is available on request, see `data/azure/Azure_User_Assignment.README.md`) |
| `EMBEDDING` | `sbert` | `sbert`, `glove`, `fasttext`, `word2vec` |
| `METRIC` | `modified` | `modified`, `modified_no_delta`, `unmodified` |
| `NUM_CLUSTERS` | `5` | number of K-Means clusters |
| `DELTA` | `0.1` | share of user-permission pairs that may stay uncovered (ignored by `modified_no_delta`) |
| `STRATEGIES` | `["standard", "global"]` | which miners to run (`noclust` also available) |
| `OUTPUT_DIR` | `outputs/miner` | output folder |

Fixed inside the notebook functions: α = 0.5, K-Means `random_state=42`, Jaccard bands 0.7 / 0.3 (High / Medium / Low), cohesion 1.0 for single-permission roles.

## Outputs

```
outputs/miner/<run name>/
├── config.json              every setting used
├── roles_<strategy>.json    the mined roles
├── ua_<strategy>.json       the mined UA: each user's role indices, a role given only to users who hold all of its permissions
├── jaccard_<strategy>.csv   perform_jaccard_mapping: closest ground-truth role for each mined role
├── cohesion_<strategy>.csv  cohesion of every mined role
├── metrics.json             all numbers, per strategy, plus ground-truth cohesion and PYTHONHASHSEED
└── summary.csv              one row per strategy
```

The numbers for every metric and embedding are in [docs/results.md](../../docs/results.md).

## Dependencies

`numpy`, `pandas`, `scipy` and `scikit-learn` are always installed (`pip install -e .`). SBERT and GloVe/FastText/Word2Vec need `pip install -e ".[embeddings]"`. As in the notebooks, the gensim models download on first use into `~/gensim-data` (about 130 MB for GloVe, 1 GB for FastText, 1.6 GB for Word2Vec).
