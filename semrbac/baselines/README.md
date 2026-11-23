# Baselines

The semantic role miner is compared with three baselines. All three are in this folder:

| Baseline (`BASELINE`) | Method | Runs | Needs |
|---|---|---|---|
| `unmodified` | The miner with the original selection rule: roles are picked by coverage only. | `unmodified_sbert`, `unmodified_glove`, `unmodified_fasttext`, `unmodified_word2vec` | nothing extra (the embedding model downloads on first use) |
| `llm` | A language model groups the permissions into roles from their names and descriptions. | `llm` | Ollama (or saved answers) |
| `llm_with_upa` | As `llm`, plus the users' permission sets (the UPA). | `llm_with_upa` | Ollama (or saved answers) |

Every set of roles is scored against the same **ground truth**: Azure's own 115 built-in roles, the `Role` column of `data/azure/Azure_Permission_Assignment.csv`. The scoring code is shared ([semrbac/evaluate/](../evaluate/README.md)), so the numbers mean the same thing for the miner, the baselines and the ground truth.

```bash
python -m semrbac.baselines                                 # unmodified_sbert
python -m semrbac.baselines --run unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec
python -m semrbac.baselines --run llm llm_with_upa          # needs Ollama
python -m semrbac.baselines --list                          # every run, with a one-line description

# score the released LLM answers, no model needed:
python -m semrbac.baselines --run llm \
    --saved-answers data/synthetic/azure_miner-baselines_llama3.1-8b/llm
python -m semrbac.baselines --run llm_with_upa \
    --saved-answers data/synthetic/azure_miner-baselines_llama3.1-8b/llm_with_upa
```

Set `PYTHONHASHSEED=0` before the `unmodified` runs to get the same roles every time, as for the miner.

## Files

| File | Contents |
|---|---|
| `unmodified.py` | The unmodified metric: `delta_approx_rmp`, `delta_approx_rmp_global`, `semantic_role_miner`, `semantic_role_miner_global` |
| `llm.py` | The LLM baselines: `build_prompt`, the model call, `parse_roles`, `mine_llm` |
| `config.py` | `Config` (every setting and its default) and the runs from [configs/baselines.json](../../configs/baselines.json) |
| `__main__.py` | Command line: runs each baseline, scores it, saves the results |

## The unmodified metric

The unmodified metric is the selection rule of the original role-mining method. It is the miner with one step changed, so the comparison shows the effect of the modified metric alone.

| Step | Miner (modified metric) | Unmodified metric |
|---|---|---|
| Data, UPA | `load_data` | the same |
| Embedding and K-Means clusters | Sentence-BERT (or GloVe, FastText, Word2Vec), K = 5 | the same |
| Candidates | FastMiner in each cluster | the same |
| **Selection** (`delta_approx_rmp`) | new pairs covered **and** the cohesion of the candidate | the candidate covering the **most still-uncovered pairs**; cohesion is not used |
| Stopping rule | (1 - DELTA) of the pairs covered | the same |
| Strategies | standard and global | the same |
| Scoring | coverage, Jaccard to the ground truth, cohesion | the same |

The descriptions still decide the clusters, so permissions of different areas never share a role; inside a cluster, roles are chosen for coverage only. Candidates are sorted by area (size x number of users holding them) before selection.

- **Code.** `unmodified.py` holds the same functions as the original notebooks in [legacy/Semantic_RBAC_Project/notebooks/UnmodifiedMetrics/](../../legacy/Semantic_RBAC_Project/notebooks/) (`UM_sbert`, `UM_glove`, `UM_fasttext`, `UM_word2vec`; only the embedding differs). [tests/test_notebook_sync.py](../../tests/test_notebook_sync.py) checks them character for character.
- **How it runs.** An `unmodified` run calls the miner's own command (`semrbac/miner/__main__.py: run`) with `METRIC = unmodified`, so data loading, clustering, candidates and scoring are the miner's code. The miner keeps `unmodified` as a `METRIC` value for this reason.
- **Outputs.** The same files as the miner, in `outputs/baselines/<run name>/` (see [Outputs](#outputs)).

## The two LLM baselines

| Run (`BASELINE`) | Model input |
|---|---|
| `llm` | Each permission's name and description. No user data. |
| `llm_with_upa` | The same, plus the **UPA** (user-permission assignment). |

The UPA lists the distinct sets of permissions that real users hold, and the number of users holding each set. With it, the model is solving the same task as the role miner.

- **IDs.** Permissions get short IDs (P1, P2, ...), so the prompt stays short and the answer can be checked.
- **Batches.** Catalogues larger than `MAX_PERMISSIONS_PER_PROMPT` are split into batches by permission name. The Azure data needs 4 batches.
- **Role holders.** A user counts as holding a role only when they already have all of its permissions. This is the same rule the miner and the ground truth are scored with.

## The prompt

```text
You are a cloud architect who designs role-based access control (RBAC).

Group the permissions below into roles, the way an administrator designs roles for job functions.
- Every role should serve one job function and hold permissions that belong together.
- A permission may appear in more than one role. Try to use every permission at least once.
- Use only the permission IDs listed below.

PERMISSIONS (ID: name - description):
P1: [permission name] - [description]
...

USERS' PERMISSION SETS (...; "N users" = how many hold exactly that set):     <- llm_with_upa only
- [N] users: P1, P4, P9
...
Design roles so that each set above is the union of some of your roles, and no role contains a permission
that a user holding it would not already have.

Answer with JSON only, in this form:
{"roles": [{"name": "short role name", "permissions": ["P1", "P2"]}]}
```

The prompt names no vendor or organisation. If `PLATFORM_NAME` is set, it adds "The roles are for [platform]." to the first line.

The released runs were made with an earlier opening line: "You are an access-control expert for Microsoft Azure." The exact prompts they used are saved with their answers.

## Scoring saved answers

Every prompt and answer is saved, in `prompts/` and `responses/`. `--saved-answers <run folder>` reads a saved run's `responses/` instead of calling the model, and copies its `prompts/` unchanged. It writes to `outputs/baselines/<run name>_saved_answers/`.

With it, anyone can check the released LLM numbers without Ollama. `tests/test_baselines.py` checks that the released answers turn back into the released roles.

LLM answers can differ between machines and Ollama versions, even with temperature 0 and a fixed seed. For this reason the answers are released along with the roles.

## Results

The numbers for the Azure data, next to the miner and the ground truth, are in [docs/results.md](../../docs/results.md#role-miner-and-baselines). The runs, with every prompt and answer, are in [data/synthetic/azure_miner-baselines_llama3.1-8b/](../../data/synthetic/azure_miner-baselines_llama3.1-8b/README.md).

## Outputs

`unmodified` runs (the miner's files):

```
outputs/baselines/unmodified_<embedding>/
├── config.json              every setting used (METRIC = unmodified)
├── roles_<strategy>.json    the mined roles
├── jaccard_<strategy>.csv   closest ground-truth role for each role
├── cohesion_<strategy>.csv  cohesion of every role
├── metrics.json             all numbers, per strategy, plus ground-truth cohesion
└── summary.csv              one row per strategy
```

`llm` and `llm_with_upa` runs:

```
outputs/baselines/<run name>/          (or <run name>_saved_answers/)
├── config.json       every setting used
├── roles.json        the roles (lists of permission names)
├── role_names.json   the name the model gave each role
├── jaccard.csv       closest ground-truth role for each role (perform_jaccard_mapping)
├── metrics.json      all numbers (same fields as the miner; sanity checks under "extra")
├── llm_log.json      batches, unparseable answers, unknown IDs, permissions left out
├── prompts/          the prompt of every batch
└── responses/        the model's answer to every batch
```

## Settings

Defaults in the `Config` class of [config.py](config.py); each run in [configs/baselines.json](../../configs/baselines.json) changes only `BASELINE` and, for `unmodified`, `EMBEDDING`:

| Key | Default | Used by | Meaning |
|---|---|---|---|
| `BASELINE` | `unmodified` | all | `unmodified`, `llm` or `llm_with_upa` |
| `USERS_FILE`, `PERMISSIONS_FILE` | the Azure files | all | same data as the miner |
| `EMBEDDING` | `sbert` | all | `unmodified`: clusters the permissions and scores cohesion; LLM: scores cohesion only |
| `NUM_CLUSTERS`, `DELTA`, `STRATEGIES` | `5`, `0.1`, `["standard", "global"]` | `unmodified` | as in the miner |
| `LLM_BACKEND` | `ollama` | LLM | `ollama`, or `openai` (reads `OPENAI_API_KEY`) |
| `LLM_MODEL` | `llama3.1:8b` | LLM | model name for the back-end |
| `LLM_TEMPERATURE`, `LLM_SEED` | `0.0`, `42` | LLM | as deterministic as the back-end allows |
| `LLM_CONTEXT_WINDOW` | `32768` | LLM | Ollama context size, in tokens |
| `PLATFORM_NAME` | `""` | LLM | optional; names the platform in the prompt |
| `MAX_PERMISSIONS_PER_PROMPT` | `150` | LLM | batch size |
| `OUTPUT_DIR` | `outputs/baselines` | all | results go to `OUTPUT_DIR/<run name>/` |
````
