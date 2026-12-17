# Run card: aws_generator-20-roles-60-80_llama3.1-8b

The 20 AWS managed policies of `data/aws/AWS_Role_Descriptions.csv`, generated and validated with [run_scenarios.py](../../../semrbac/generator/run_scenarios.py) `--platform aws-large`: the best AWS setting (rag-few-shot-similar, `range`) with a **larger count**. Everything not listed below is as in [aws_generator-20-roles-scenarios_llama3.1-8b](../aws_generator-20-roles-scenarios_llama3.1-8b/README.md).

| Setting | This run | AWS run |
|---|---|---|
| Strategy x count rule | `rag-few-shot-similar__range` only | all six strategies x `range`, `fixed`, `per-role-gt` |
| Count (`range`) | 60-80 (`PERMISSION_COUNT_MIN` 60, `PERMISSION_COUNT_MAX` 80; `PERMISSION_COUNT` 70, `PERMISSION_COUNT_CAP` 80) | 40-60 |
| Knowledge base entries per prompt (`RAG_TOP_K`) | 80 | 60 |
| Tokens per answer (`LLM_MAX_TOKENS`) | 4,096 | 3,072 |

| | Precision (= alignment) | Recall | F1 | Permissions per policy |
|---|---|---|---|---|
| range 60-80 (this run) | 0.7212 | 0.3143 | 0.4378 | 43.5 |
| range 40-60 | 0.7497 | 0.2833 | 0.4112 | 37.8 |

**The model writes fewer than asked.** Asked for 60-80 permissions, `llama3.1:8b` wrote 47.7 per policy on average (43.5 after de-duplication at 0.95), so the larger count raises recall by only 0.03. A real policy holds 188.5 permissions on average (6 to 1,145), so recall stays low.

One sub-folder, `rag-few-shot-similar__range`, with `drafts/` (prompt and answer per policy), `canonical_permission_namespace.csv`, `final_role_permission_map.json`, `generation_settings.json`, and the validation JSON and PDF. [summary.md](summary.md) and `summary.csv` list the scenario. The numbers are discussed in [docs/results.md](../../../docs/results.md#aws-20-roles).
