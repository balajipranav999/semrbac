# Run card: aws_generator-20-roles-scenarios_llama3.1-8b

All 20 AWS managed policies of `data/aws/AWS_Role_Descriptions.csv`. The **RBAC Role Permission Generator** wrote and validated every policy with [run_scenarios.py](../../../semrbac/generator/run_scenarios.py) `--platform aws`, with the counts **sized for AWS policies**. Everything not listed below is as in the Azure run ([azure_generator-115-roles-all-scenarios_llama3.1-8b](../azure_generator-115-roles-all-scenarios_llama3.1-8b/README.md)).

| Setting | Value |
|---|---|
| LLM | `llama3.1:8b` (Ollama), temperature 0.1, seed 42, at most 3,072 tokens per answer |
| Prompt opening | "You are a cloud architect who designs role-based access control (RBAC). The roles are for AWS IAM." |
| Strategies | All six (`zero-shot`, `few-shot`, `few-shot-similar`, `rag`, `rag-few-shot`, `rag-few-shot-similar`), under every count rule |
| Count rules | `fixed` (50), `range` (40-60), `per-role-gt` (the real count of each policy from `data/aws/AWS_Role_Permission_Counts.csv`, lowered to 60 when larger: `PERMISSION_COUNT_CAP`) |
| Example policies | `data/aws/AWS_Permission_Assignment.csv`; the policy being generated is never its own example; `-similar`: the 2 policies whose descriptions are closest in meaning, 3 permissions each |
| Knowledge base (RAG) | `data/aws/knowledge_base/aws_service_actions.csv`: the whole AWS action catalogue of the Service Authorization Reference (23,884 actions, 476 services; no policy data). 60 entries per prompt, searched with the policy name + description; each entry is embedded with its service prefix ("dynamodb: Grants permission to ...") |
| Namespace | drafts de-duplicated with Sentence-BERT `all-MiniLM-L6-v2`, threshold **0.95** (Azure: 0.85) |
| Validation | Sentence-BERT `all-MiniLM-L6-v2`, Hungarian matching against `data/aws/AWS_Permission_Assignment.csv`; precision = alignment score, recall = total pair similarity / real permissions, F1 = harmonic mean. Pairs with similarity 0.7 or more are counted as `match_precision` / `match_recall` / `match_f1` in each validation JSON |

**Counts larger than Azure's.** Real policies hold 188.5 permissions on average (6 to 1,145; median 99.5), against 13.9 for Azure roles. A policy answered with $n$ perfect permissions has recall at most $n$ / real count; averaged over the 20 policies the ceiling is 0.17 for 10 permissions, 0.29 for 20, 0.52 for 50 and 0.58 for 60. The Azure counts (10, 5-20) would cap recall far below what the model can reach, so the counts are raised to 50 and 40-60.

**Namespace threshold 0.95.** The actions of one AWS service often differ only in their object ("describe a table", "describe a backup"). At 0.85 even the real policies would be merged from 3,769 to 2,492 permissions (a third lost); at 0.95 to 3,510 (7%).

**Few-shot-similar shows the sibling policy.** For 18 of the 20 policies the closest description is the other policy of the same service (for example `AmazonS3ReadOnlyAccess` for `AmazonS3FullAccess`), whose actions overlap with the policy being generated; read the `-similar` numbers as an upper bound.

One sub-folder per scenario (`<strategy>__<count rule>`), each with `drafts/` (prompt and answer per policy), `canonical_permission_namespace.csv`, `final_role_permission_map.json`, `generation_settings.json`, and the validation JSON and PDF. [summary.md](summary.md) and `summary.csv` list the scenarios. The numbers are discussed in [docs/results.md](../../../docs/results.md#aws-20-roles).
