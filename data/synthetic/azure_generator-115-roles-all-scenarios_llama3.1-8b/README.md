# Run card: azure_generator-115-roles-all-scenarios_llama3.1-8b

All 115 roles of `data/azure/Azure_Roles_Description.csv`. The **RBAC Role Permission Generator** (role-permission assignment) wrote and validated every role in 20 scenarios (strategy x count rule) with [run_scenarios.py](../../../semrbac/generator/run_scenarios.py). The **UA generator** (user-role assignment) can give synthetic users the roles of any of these role maps with [run_ua_scenarios.py](../../../semrbac/generator/run_ua_scenarios.py). Defaults in `config.py`.

## RBAC Role Permission Generator (role-permission)

| Setting | Value |
|---|---|
| LLM | `llama3.1:8b` (Ollama), temperature 0.1, seed 42 |
| Prompt opening | "You are a cloud architect who designs role-based access control (RBAC)." (no platform named) |
| Strategies | `zero-shot`, `few-shot` (2 example roles with 3 permissions each, never the role being generated), `rag`, `rag-few-shot` |
| Example selection | default: drawn at random with the seed; `-similar`: the 2 roles whose descriptions are closest in meaning (`FEW_SHOT_SELECTION = "similar"`); `-noseed`: drawn at random without a seed, as in the original study (`"random-unseeded"`, `per-role-gt` only) |
| Example roles | `data/azure/Azure_Example_Roles.csv` (the same rows as the ground truth) |
| Count rules | `fixed` (10), `range` (5-20), `per-role-gt` (the real count of each role; reads the ground truth) |
| Knowledge base | [entra_actions_chunks.json](../../azure/knowledge_base/entra_actions_chunks.json): 913 Microsoft Entra actions with descriptions, no role data |
| RAG | 25 closest entries, shown as plain descriptions (no action names) |
| Namespace | drafts de-duplicated with Sentence-BERT `all-MiniLM-L6-v2`, threshold 0.85 |
| Validation | Sentence-BERT `all-MiniLM-L6-v2`, Hungarian matching against `data/azure/Azure_Permission_Assignment.csv`; precision = alignment score (mean similarity of the matched pairs), recall = total pair similarity / real permissions, F1 = harmonic mean of the two |

One sub-folder per scenario (`<strategy>__<count rule>`), each with `drafts/` (prompt and answer per role), `canonical_permission_namespace.csv`, `final_role_permission_map.json`, `generation_settings.json`, and the validation JSON and PDF. [summary.md](summary.md) and `summary.csv` list the 20 scenarios.

## Optional: UA generator (user-role)

A UA scenario is one role map x one UA method. Not run for this release; run it with:

```bash
python semrbac/generator/run_ua_scenarios.py --scenarios data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b --out outputs/generator/scenarios_ua
```

| Setting | Value |
|---|---|
| Role maps | the 20 PA scenarios above, plus `ground-truth` (the real permissions of the 115 roles) |
| Users | 671: as many as the Azure users who hold a role (`data/azure/Azure_User_Assignment.csv`) |
| Roles per user | 1 to 3; every role goes to at least one user |
| UA methods | `random` (baseline), `cluster-spread`, `cluster-cohesive` (roles grouped by meaning), `llm` |
| Comparison | with the Azure user-role assignment data: Hamming similarity, Jaccard and cosine |
| Mining | semantic role miner on each synthetic UPA, scored against the role map's own roles |

The PA numbers are in [docs/results.md](../../../docs/results.md#rbac-role-permission-generator).
