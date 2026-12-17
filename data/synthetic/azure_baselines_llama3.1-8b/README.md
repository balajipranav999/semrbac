# Run card: azure_baselines_llama3.1-8b

**Purpose.** Two simple baselines that use a language model to design roles: the LLM is given all Azure permissions and asked to group them into roles. `llm` sees only the permission names and descriptions; `llm_with_upa` also sees which permission sets users actually hold. This folder saves every prompt and answer of those two runs. It is the source of the "Baseline: LLM / LLM-with-UPA" row in the role-mining results ([docs/results.md](../../../docs/results.md)), and lets anyone score that row without running a model (see [Scoring without an LLM](#scoring-without-an-llm)).

The baselines' code is in [semrbac/baselines/](../../../semrbac/baselines/README.md). They were run on the Azure data and scored against the ground truth, Azure's own 115 roles:

```bash
python -m semrbac.baselines --run llm llm_with_upa
```

| Setting | Value |
|---|---|
| Data | `data/azure/`: 571 permissions with descriptions; 671 users holding 528 of them |
| LLM | `llama3.1:8b` (Ollama, CPU only), JSON mode |
| Prompt opening | "You are an access-control expert for Microsoft Azure." The current default is "You are a cloud architect who designs role-based access control (RBAC).", with no platform named. `--saved-answers` keeps the saved prompts and gives the same roles. |
| Temperature / seed / context | 0.0 / 42 / 32768 tokens |
| Permissions per prompt | 150 (4 batches) |
| Role holders | users who already have all of its permissions (the same rule as for every other method and the ground truth) |
| Cohesion embedding | Sentence-BERT |

| Folder | Run | Prompt contains |
|---|---|---|
| `llm/` | `llm` | permission names and descriptions |
| `llm_with_upa/` | `llm_with_upa` | the same, plus the UPA (user-permission assignment): the distinct permission sets users hold and the number of users holding each |

The `llm_with_upa/` prompts are not public: they list the users' permission sets, which come from the Azure user file (available on request, see [Azure_User_Assignment.README.md](../../azure/Azure_User_Assignment.README.md)). Its answers, roles and numbers are included.

Each folder's `config.json` lists every setting used. These runs were saved when the run name was stored as `CONFIG_NAME`; the command line now writes `RUN_NAME`.

The numbers (roles, coverage, Jaccard, cohesion, roles nobody holds, permissions left out, run time) are in [docs/results.md](../../../docs/results.md#role-miner-and-baselines); each folder's `metrics.json` and `llm_log.json` hold them.

## Scoring without an LLM

`responses/` holds the model's answers. `--saved-answers` rebuilds the roles from them and scores them, with the same numbers:

```bash
python -m semrbac.baselines --run llm \
    --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm
python -m semrbac.baselines --run llm_with_upa \
    --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm_with_upa
```

`tests/test_baselines.py` checks that the roles rebuilt from the saved answers equal `roles.json`. Both commands need the Azure user file for scoring.

## Files (in each of `llm/` and `llm_with_upa/`)

| File | Content |
|---|---|
| `prompts/batch_<n>.txt`, `responses/batch_<n>.json` | Every prompt and the model's answer to it (`prompts/` only in `llm/`) |
| `roles.json`, `role_names.json` | The roles (permission names) and the names the LLM gave them |
| `jaccard.csv` | The closest ground-truth role for each role |
| `metrics.json` | All the numbers above, with the sanity checks under `extra` |
| `llm_log.json` | Batches, unparseable answers, unknown IDs and permissions in no role |
| `config.json` | Every setting, in the current config format (paths relative to the repository root) |
