# Baselines

The methods the semantic miner is compared against. They live in [semrbac/baselines/](../semrbac/baselines/), read the same data as the miner (`load_data`), and are scored by the same code ([semrbac/evaluate/](../semrbac/evaluate/)), so every number in the comparison table means the same thing.

```bash
python -m semrbac.baselines --config configs/baselines/syntactic.json configs/baselines/boolean.json
python -m semrbac.baselines --config configs/baselines/llm_llama3.1-8b.json      # needs Ollama
```

## The four baselines

| Baseline | File | Uses descriptions? | Uses user data? | Can add access? | Needs |
|---|---|---|---|---|---|
| Syntactic | `syntactic.py` | no | yes | no | nothing |
| Boolean | `boolean.py` | no | yes | **yes** | nothing |
| LLM | `llm.py` | yes | no | yes, if `ASSIGNMENT_MIN_OVERLAP` < 1 | Ollama or an OpenAI key |
| LLM-with-UPA | `llm_upa.py` | yes | yes (in the prompt) | yes, if `ASSIGNMENT_MIN_OVERLAP` < 1 | Ollama or an OpenAI key |

### Syntactic

The classic role miner: the coverage-only `delta_approx_rmp` (in `semrbac/miner/unmodified.py`) run once on the whole user-permission matrix. FastMiner candidates, then greedy selection by coverage only until (1 - `DELTA`) coverage. It never looks at what permissions mean and does not cluster.

This is not the same as the `unmodified_*` miner configs: those use the same coverage-only rule, but inside semantic clusters. Comparing the three separates the effect of the clusters from the effect of the semantic selection metric.

### Boolean

Boolean matrix factorisation of the user-permission matrix:

1. For every permission *i*, a candidate role holds every permission *j* that most holders of *i* also hold (share ≥ `BOOLEAN_THRESHOLD`).
2. Roles are added greedily. Each one is scored by `BOOLEAN_BONUS` x (held pairs it covers) - `BOOLEAN_PENALTY` x (pairs it adds that the user did not have). A user gets the role only if that improves their own score.
3. It stops at `MAX_ROLES` or when nothing improves.

This baseline decides the user-role assignment itself, and may give users permissions they did not have. These show up as **false positives**.

### LLM

The LLM sees the permission names and descriptions only (no user data) and groups them into job-function roles, the way an administrator would. Permissions get short IDs (P1, P2, ...) so the prompt is short and the answer can be checked. Catalogues larger than `MAX_PERMISSIONS_PER_PROMPT` are split into batches by permission name.

### LLM-with-UPA

The same, but the prompt also lists the distinct permission sets users hold, with how many users hold each one. The LLM is asked for roles whose unions rebuild those sets without giving extra access: the same task the role miners solve.

### LLM details

- Temperature 0 and a fixed seed by default; answers are requested in JSON mode.
- Every prompt and answer is saved in `prompts/` and `responses/`, and `llm_log.json` counts unparseable answers, unknown IDs and permissions left out of every role.
- `REPLAY_DIR`: point it at a saved `responses/` folder to re-score a run without calling the LLM. This is how released LLM runs can be checked by anyone.
- Who gets which LLM role: a user gets a role when they hold at least `ASSIGNMENT_MIN_OVERLAP` of its permissions (default 1.0 = all of them, so no access is added).

## Outputs

```
outputs/baselines/<config name>/
├── config.json       every setting used
├── roles.json        the roles (lists of permission names)
├── assignment.json   user -> role indexes
├── jaccard.csv       closest real role for each role (perform_jaccard_mapping)
├── metrics.json      all numbers (same fields as the miner; extra checks under "extra")
└── prompts/, responses/, role_names.json, llm_log.json    (LLM baselines only)
```

## Settings

| Key | Default | Used by |
|---|---|---|
| `BASELINE` | `syntactic` | all: `syntactic`, `boolean`, `llm` or `llm_upa` |
| `USERS_FILE`, `PERMISSIONS_FILE` | Azure files | all |
| `DELTA` | `0.1` | syntactic |
| `BOOLEAN_THRESHOLD`, `BOOLEAN_BONUS`, `BOOLEAN_PENALTY`, `MAX_ROLES` | `0.8`, `1.0`, `1.0`, `200` | boolean |
| `LLM_BACKEND`, `LLM_MODEL` | `ollama`, `llama3.1:8b` | llm, llm_upa (`openai` reads `OPENAI_API_KEY`) |
| `LLM_TEMPERATURE`, `LLM_SEED`, `LLM_CONTEXT_WINDOW` | `0.0`, `42`, `32768` | llm, llm_upa |
| `PLATFORM_NAME` | `Microsoft Azure` | llm, llm_upa (used in the prompt) |
| `MAX_PERMISSIONS_PER_PROMPT` | `150` | llm, llm_upa |
| `REPLAY_DIR` | `null` | llm, llm_upa |
| `ASSIGNMENT_MIN_OVERLAP` | `1.0` | llm, llm_upa |
| `EMBEDDING` | `sbert` | evaluation only (cohesion): `sbert`, `glove`, `fasttext`, `word2vec` or `tfidf` |

Jaccard bands (0.7 / 0.3) and the cohesion of single-permission roles (1.0) are fixed in the evaluation functions; see [evaluate.md](evaluate.md).

## Adding a baseline

1. Add `semrbac/baselines/<name>.py` with a function that returns roles (and, if it decides them, the user-role assignment).
2. Add the name to `BASELINES` in `__init__.py` and a branch in `__main__.py`.
3. Add `configs/baselines/<name>.json` and a test in `tests/test_baselines.py`.
4. Add the run to `scripts/reproduce_paper.sh`.
