# Run card: azure_generator-scenarios_llama3.1-8b

The first 30 roles of `data/azure/Azure_Roles_Description.csv`, generated and validated by [run_scenarios.py](../../../semrbac/generator/run_scenarios.py) with the defaults in `config.py`.

| Setting | Value |
|---|---|
| LLM | `llama3.1:8b` (Ollama), temperature 0.1, seed 42, CPU only |
| Prompt opening | "You are an access-control expert for Microsoft Entra ID (Azure)." The current default is "You are a cloud architect who designs role-based access control (RBAC)." with no platform named; the rest of the prompt is unchanged |
| Count rule | range: 5 to 20 permissions per role (no ground-truth counts) |
| Knowledge base | [entra_resource_actions.csv](../../azure/knowledge_base/entra_resource_actions.csv): 917 Microsoft Entra actions with descriptions, no role data |
| RAG | 25 closest entries, shown as plain descriptions (no action names) |
| Validation | Sentence-BERT `all-MiniLM-L6-v2`, Hungarian matching; match F1 counts pairs with similarity at least 0.7 |

The numbers are in [docs/results.md](../../../docs/results.md#role-generator); [summary.md](summary.md) and `summary.csv` are the generated summary files.

The other count rules (`per-role-gt`, `auto`, `fixed`) can be added with `run_scenarios.py --roles 30 --only ...`; the run resumes and skips finished scenarios.

Each sub-folder has `drafts/` (prompt and answer per role), the namespace, the role map, `generation_settings.json`, and the validation JSON and PDF.
