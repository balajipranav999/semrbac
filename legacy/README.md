# legacy/

**You do not need this folder to use SemRBAC.** It holds reference copies of the project's earlier repositories, including the original experiment notebooks, so anyone can trace the code and results. Nothing in the `semrbac` package reads from here.

## What is here

| Folder | What it holds | Where that work lives in the package |
|---|---|---|
| [Semantic_RBAC_Project/](Semantic_RBAC_Project/) | Semantic role miner: the 10 `MM_*` / `UM_*` experiment notebooks, Azure CSVs, analysis notes | Functions: `semrbac/miner/`. Data: `data/azure/` |
| [RBAC_Generator/](RBAC_Generator/) | LLM role generator (Python scripts + Streamlit app), as originally run | Code: `semrbac/generator/` (reworked, see below). Data: `data/azure/`. Saved run: `data/synthetic/` |

## Rules

- These folders are read-only. Make changes in the package instead.

## Notebooks

The original experiment notebooks are in [Semantic_RBAC_Project/notebooks/](Semantic_RBAC_Project/notebooks/) (`ModifiedMetrics/MM_*`, `UnmodifiedMetrics/UM_*`). Open one from its folder and run it top to bottom; it reads the CSV copies next to it. The package runs the same functions (a test checks this character for character).

The notebooks here read their own CSV copies. The permission copies hold the same roles, permissions and descriptions as `data/azure/` (plus 11 extra, almost empty columns). The user file `Azure_User_Assignment.csv` is not in the public repository (available on request, see [data/azure/Azure_User_Assignment.README.md](../data/azure/Azure_User_Assignment.README.md)); to run a notebook, put a copy next to it.

## Generator files

| Here | In the package |
|---|---|
| `main.py`, `app.py`, `config.py`, `llm_generator.py`, `pipeline_validation.py`, `report_generator.py`, `knowledge_base_builder.py`, `utils_data.py`, `test.py`, `analyse_test_results.py` | same names in `semrbac/generator/` |
| `pipeline_namespace.py` | `semrbac/generator/pipeline_generation.py` |
| `Azure_*.csv`, `graph-api.pdf` | `data/azure/` |
| `knowledge_base_*` (text chunks of the whole PDF) | `data/azure/knowledge_base/` now holds permission entries only |
| `generated_role_permissions/`, `canonical_permission_namespace.csv`, `final_role_permission_map.json`, `validation_*` | `data/synthetic/azure_rag-few-shot_llama3.1-8b/` |

What changed in `semrbac/generator/`: generation and validation are separate steps, and generation reads no ground truth (the original prompt asked for exactly the real number of permissions; now the count is a setting). It is no longer tied to Azure (`PLATFORM_NAME`, any roles CSV), RAG is optional and a `zero-shot` strategy was added, a no-LLM retrieval baseline is scored next to the model, the knowledge base keeps only permission entries, and the web UI was redesigned. Details: [semrbac/generator/README.md](../semrbac/generator/README.md).
