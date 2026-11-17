# legacy/

**You do not need this folder to use SemRBAC.** It holds reference copies of the project's earlier repositories, so anyone can trace the code and numbers. Nothing in the `semrbac` package reads from here.

## What is here

| Folder | What it holds | Where that work lives in the package |
|---|---|---|
| [Semantic_RBAC_Project/](Semantic_RBAC_Project/) | Semantic role miner: 10 `MM_*` / `UM_*` notebooks, Azure CSVs, analysis notes | Notebooks: `notebooks/ModifiedMetrics/`, `notebooks/UnmodifiedMetrics/`. Functions: `semrbac/miner/`. Data: `data/azure/`. Notes: `docs/reports/` |
| [RBAC_Generator/](RBAC_Generator/) | LLM role generator (Python scripts + Streamlit app) | Code: `semrbac/generator/` (same file names). Data: `data/azure/`. Saved run: `data/synthetic/` |

## Rules

- These folders are read-only. Make changes in the package instead.

## Notebook to config

| Notebook | Config |
|---|---|
| `notebooks/ModifiedMetrics/MM_sbert.ipynb` | `configs/miner/modified_sbert.json` |
| `notebooks/ModifiedMetrics/MM_glove.ipynb` | `configs/miner/modified_glove.json` |
| `notebooks/ModifiedMetrics/MM_fasttext.ipynb` | `configs/miner/modified_fasttext.json` |
| `notebooks/ModifiedMetrics/MM_word2vec.ipynb` | `configs/miner/modified_word2vec.json` |
| `notebooks/ModifiedMetrics/MM_sbert_experiments.ipynb` | `configs/miner/modified_sbert_no_delta.json` |
| `notebooks/ModifiedMetrics/MM_sbert_hierarchy.ipynb` | `configs/miner/modified_sbert.json` (mining part) |
| `notebooks/UnmodifiedMetrics/UM_sbert.ipynb` | `configs/miner/unmodified_sbert.json` |
| `notebooks/UnmodifiedMetrics/UM_glove.ipynb` | `configs/miner/unmodified_glove.json` |
| `notebooks/UnmodifiedMetrics/UM_fasttext.ipynb` | `configs/miner/unmodified_fasttext.json` |
| `notebooks/UnmodifiedMetrics/UM_word2vec.ipynb` | `configs/miner/unmodified_word2vec.json` |

The package runs the same functions, so it gives the same roles as the notebook.

The notebooks here read their own CSV copies. Those hold the same users, roles, permissions and descriptions as `data/azure/`; the permission file also has 11 extra, almost empty columns, which are not in `data/azure/`.

## Generator files

| Here | In the package |
|---|---|
| `main.py`, `app.py`, `config.py`, `llm_generator.py`, `pipeline_*.py`, `report_generator.py`, `knowledge_base_builder.py`, `utils_data.py`, `test.py`, `analyse_test_results.py` | same names in `semrbac/generator/` |
| `Azure_*.csv`, `graph-api.pdf`, `knowledge_base_*` | `data/azure/` |
| `generated_role_permissions/`, `canonical_permission_namespace.csv`, `final_role_permission_map.json`, `validation_*` | `data/synthetic/azure_rag-few-shot_llama3.1-8b/` |
