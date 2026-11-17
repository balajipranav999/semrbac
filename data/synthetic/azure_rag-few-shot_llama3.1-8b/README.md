# Run card: azure_rag-few-shot_llama3.1-8b

Saved output of one generator run.

| Setting | Value |
|---|---|
| Dataset | `data/azure/` |
| Strategy | `rag-few-shot` |
| LLM | `llama3.1:8b` (Ollama) |
| Embedding model | `all-MiniLM-L6-v2` |
| Roles used to build the namespace | 10 (`NUM_ROLES_FOR_NAMESPACE`) |
| Deduplication threshold | 0.85 |
| Temperature / seed | not recorded |

## Files

| File | Content |
|---|---|
| `drafts/` | Raw LLM permission drafts, one `.txt` per role |
| `canonical_permission_namespace.csv` | De-duplicated canonical permission vocabulary |
| `final_role_permission_map.json` | Each role's drafts mapped onto the canonical namespace |
| `validation_results_rag-few-shot.json` | Per-role precision, recall and alignment, plus summary metrics |
| `validation_report_rag-few-shot.pdf` | Human-readable report with matches and misses highlighted |
