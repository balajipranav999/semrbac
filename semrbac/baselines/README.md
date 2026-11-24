# Baselines

Baseline methods for designing roles, scored with the same code and against the same ground truth as every other method, so their numbers can be compared directly with any set of roles.

| Run (`BASELINE`) | Method | Model input |
|---|---|---|
| `llm` | A language model groups the permissions into roles. | Each permission's name and description. No user data. |
| `llm_with_upa` | As `llm`, with the users' access as extra input. | The same, plus the **UPA** (user-permission assignment). |

The **ground truth** is Azure's own 115 built-in roles, the `Role` column of `data/azure/Azure_Permission_Assignment.csv`. Scoring is done by [semrbac/evaluate/](../evaluate/README.md): coverage, Jaccard to the closest ground-truth role, cohesion and sanity checks.

```bash
python -m semrbac.baselines                           # llm
python -m semrbac.baselines --run llm llm_with_upa    # needs Ollama
python -m semrbac.baselines --list                    # every run, with a one-line description

# score the released answers, no model needed (one run at a time):
python -m semrbac.baselines --run llm \
    --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm
python -m semrbac.baselines --run llm_with_upa \
    --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm_with_upa
```

## Files

| File | Contents |
|---|---|
| `llm.py` | `build_prompt`, the model call, `parse_roles`, `mine_llm` |
| `config.py` | `Config` (every setting and its default) and the runs from [configs/baselines.json](../../configs/baselines.json) |
| `__main__.py` | Command line: runs each baseline, scores it, saves the results |

## Method

The UPA lists the distinct sets of permissions that real users hold, and the number of users holding each set. With it, the model gets the same information as a role-mining method; without it, only the permission texts.

- **IDs.** Permissions get short IDs (P1, P2, ...), so the prompt stays short and the answer can be checked.
- **Batches.** Catalogues larger than `MAX_PERMISSIONS_PER_PROMPT` are split into batches by permission name. The Azure data needs 4 batches.
- **Answer checks.** Unparseable answers, unknown IDs and permissions left out are counted in `llm_log.json`.
- **Role holders.** A user counts as holding a role only when they already have all of its permissions; the ground truth is scored with the same rule.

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

With it, anyone can check the released numbers without Ollama. [tests/test_baselines.py](../../tests/test_baselines.py) checks that the released answers turn back into the released roles.

LLM answers can differ between machines and Ollama versions, even with temperature 0 and a fixed seed. For this reason the answers are released along with the roles.

## Results

The numbers for the Azure data are in [docs/results.md](../../docs/results.md#role-miner-and-baselines). The runs, with every prompt and answer, are in [data/synthetic/azure_baselines_llama3.1-8b/](../../data/synthetic/azure_baselines_llama3.1-8b/README.md).

## Outputs

```
outputs/baselines/<run name>/          (or <run name>_saved_answers/)
├── config.json       every setting used
├── roles.json        the roles (lists of permission names)
├── role_names.json   the name the model gave each role
├── jaccard.csv       closest ground-truth role for each role
├── metrics.json      all numbers (coverage, Jaccard, cohesion; sanity checks under "extra")
├── llm_log.json      batches, unparseable answers, unknown IDs, permissions left out
├── prompts/          the prompt of every batch
└── responses/        the model's answer to every batch
```

## Settings

Defaults in the `Config` class of [config.py](config.py); each run in [configs/baselines.json](../../configs/baselines.json) changes only `BASELINE`:

| Key | Default | Meaning |
|---|---|---|
| `BASELINE` | `llm` | `llm` or `llm_with_upa` |
| `USERS_FILE`, `PERMISSIONS_FILE` | the Azure files | users' roles; roles' permissions (also the ground truth) |
| `LLM_BACKEND` | `ollama` | `ollama`, or `openai` (reads `OPENAI_API_KEY`) |
| `LLM_MODEL` | `llama3.1:8b` | model name for the back-end |
| `LLM_TEMPERATURE`, `LLM_SEED` | `0.0`, `42` | as deterministic as the back-end allows |
| `LLM_CONTEXT_WINDOW` | `32768` | Ollama context size, in tokens |
| `PLATFORM_NAME` | `""` | optional; names the platform in the prompt |
| `MAX_PERMISSIONS_PER_PROMPT` | `150` | batch size |
| `EMBEDDING` | `sbert` | embedding used to score cohesion |
| `OUTPUT_DIR` | `outputs/baselines` | results go to `OUTPUT_DIR/<run name>/` |

Needs `pip install -e ".[llm]"` and, unless `--saved-answers` is used, a running Ollama with the model pulled (`ollama pull llama3.1:8b`).
