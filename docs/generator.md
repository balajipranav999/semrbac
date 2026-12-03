# RBAC Role Permission Generator

The RBAC Role Permission Generator uses a language model to draft the permissions of every given role, builds a shared permission vocabulary (the namespace), and validates the result against real roles. The scripts are in [semrbac/generator/](../semrbac/generator/). Install with `pip install -e ".[generator]"` and run from the repository root:

| Command | What it does |
|---|---|
| `streamlit run semrbac/generator/app.py` | Web UI; uploads are saved to `outputs/generator/uploads/` |
| `python semrbac/generator/main.py` | One run with the settings in `semrbac/generator/config.py` |
| `python semrbac/generator/test.py` | Several models x several runs (`MODELS_TO_TEST`) |
| `python semrbac/generator/analyse_test_results.py` | Mean and spread per model |

Settings are in `semrbac/generator/config.py` (default: RAG + few-shot, `llama3.1:8b`). Input data is read from `data/azure/` and the RAG knowledge base from `data/azure/knowledge_base/`. Drafts, namespace, validation results and PDF reports go to `outputs/generator/`; `test.py` results go to `outputs/generator/Experiment_Results/`. The released run is in `data/synthetic/`. The hosted app is <https://rbacgenerator.streamlit.app/>.

## How it works: six stages

Inputs and a knowledge base feed the prompt; the language model drafts permissions for each role; the drafts are de-duplicated, standardised and validated.

| Stage | What happens | Code |
|---|---|---|
| 1 Inputs | **Roles CSV** (`Azure_Roles_Description.csv`): role name and description; the description tells the model the role's purpose and is also the search query. **Example roles CSV** (`Azure_Example_Roles.csv`): the few-shot examples, the same rows as the ground truth; the role being generated is never shown. **Ground truth** (`Azure_Permission_Assignment.csv`): the scoring. **Permission counts** (`Azure_Role_Permission_Counts.csv`): role and number of real permissions, no permissions; the target number in `per-role` mode only. **Microsoft Entra action catalogue** (`knowledge_base/entra_resource_actions.csv`): every action the platform has, with its description; no role data. | `config.py`, `utils_data.py` |
| 2 Knowledge base | Built once (`main.py build-kb`): one entry per action (name and description), embedded with Sentence-BERT. Stored as a chunks file (JSON) and an embeddings file (NPY). A PDF can be used instead: its permission tables, or sentence windows. | `knowledge_base_builder.py` |
| 3 Generate drafts | For each role: **search** (the description is embedded and compared with every entry), **build the prompt** (role name and description, the `RAG_TOP_K` = 25 closest entries as plain descriptions, example roles, the count rule), **call the model** (the reply is cleaned to one permission per line and saved as `drafts/<role>.txt`). | `llm_generator.py`, `pipeline_generation.py` |
| 4 De-duplicate | Drafts of all roles are pooled and exact repeats removed. Sentence-BERT embeds each draft; drafts with cosine ≥ 0.85 (`DEDUPLICATION_THRESHOLD`) form a group and the shortest wording is kept; drafts in no group are kept as they are. Saved as the **namespace** CSV. | `pipeline_generation.py` |
| 5 Standardise | Each draft is replaced by its nearest namespace entry (largest cosine, no minimum), so roles that mean the same thing share one wording. Repeats within a role are removed; the role-to-permissions map is saved as JSON. | `pipeline_generation.py` |
| 6 Validate | For each role, the generated list and the real (held-out) list are embedded and every pair compared by cosine similarity. The Hungarian method (linear sum assignment) picks the one-to-one pairing with the highest total similarity. **Alignment score** = mean similarity of the pairs; **precision** = pairs / generated; **recall** = pairs / real; **match F1** = the same counting only pairs with similarity ≥ 0.7; plus permission reuse and a PDF report. | `pipeline_validation.py`, `report_generator.py` |

**Prompting strategies** (`GENERATION_STRATEGY`): `zero-shot`, `few-shot` (example roles only), `rag` (the closest knowledge-base entries), `rag-few-shot` (both, the default). One model serves all, so only the prompt changes.

**Illustrative prompt layout for one role (hybrid):**

```
SYSTEM         You are an Azure RBAC expert. List the Microsoft Entra ID
               permissions this role should have.
ROLE           Helpdesk Administrator
DESCRIPTION    Can reset passwords for non-administrators ...
DOCUMENTATION  - Reset passwords for all users
               - Read basic properties on users   ... (25 entries, no identifiers)
EXAMPLE ROLES  <other role A>: <permission>, <permission>
               <other role B>: <permission>, <permission>
TASK           Write N permissions for this role, one per line.
```

**Reading the scores.** Alignment and the count-based precision and recall use no threshold: the shorter list always finds partners, and longer lists find closer ones. Read the alignment score together with match F1, which counts only close pairs.

## Architecture

The generator is modular and class-based: two pipelines and a reporting engine. Its **namespace standardisation** step turns the free-text, run-to-run varying LLM output into one shared dictionary before it is validated against the real roles with the Hungarian method.

* **`NamespacePipeline` (builder):** generates draft permissions, groups them by meaning (SBERT) and builds the de-duplicated namespace.
* **`ValidationPipeline` (tester):** standardises each role's drafts against the namespace and validates them against the real roles with one-to-one optimal matching.
* **`LLMGenerator`:** one interface for **Ollama** (local models), **OpenAI** and **Google GenAI** (Gemini).
* **`ReportGenerator`:** PDF reports that highlight matched and unmatched permissions.

## Setup

* Python 3.10+
* Ollama installed and running (for local models).
* An OpenAI API key (optional, for GPT models) and a Google GenAI API key (optional, for Gemini models).

```bash
git clone https://github.com/balajipranav999/semrbac.git
cd semrbac
pip install -e ".[generator]"
```

Cloud models read their keys from environment variables:

```bash
export OPENAI_API_KEY="sk-..."          # Windows PowerShell: $env:OPENAI_API_KEY="sk-..."
export GEMINI_API_KEY="AIza..."         # Windows PowerShell: $env:GEMINI_API_KEY="AIza..."
```

## Files

```
semrbac/generator/
├── app.py                      Streamlit web UI
├── config.py                   central configuration and paths
├── fetch_entra_actions.py      downloads the Entra action catalogue (Graph API, read-only)
├── knowledge_base_builder.py   RAG: CSV / PDF parser and embedder
├── llm_generator.py            LLM interface (Ollama / OpenAI / Google)
├── main.py                     command-line entry point (one run)
├── pipeline_generation.py      drafts, namespace and standardisation
├── pipeline_validation.py      validation logic and metrics
├── report_generator.py         PDF reports
├── run_scenarios.py            every strategy x count rule, plus the retrieval baseline
├── test.py                     multi-model experiment runner
├── analyse_test_results.py     experiment aggregator
└── utils_data.py               data loading
```

## Usage

**Web UI.** `streamlit run semrbac/generator/app.py`. Upload the role and permission CSVs and the RAG source (CSV catalogue or PDF), choose the strategy and the model, run the pipeline and download the reports.

**Command line, one run.** `python semrbac/generator/main.py` uses the settings in `config.py`.

**Several models.** `python semrbac/generator/test.py` repeats the run for every model in `MODELS_TO_TEST`; `python semrbac/generator/analyse_test_results.py` summarises the results.

## Metrics

Alignment score, precision, recall, match precision / recall / F1 (pairs with similarity ≥ 0.7), Jaccard index, Jensen-Shannon divergence (JSD) and permission reuse rate.

## Input file formats

| File | Columns |
|---|---|
| Role descriptions (CSV) | **Role Name, Description** |
| Permission assignments (CSV) | **Role Name, Permission Description** |
| RAG source | a CSV catalogue (name and description per permission; default: `data/azure/knowledge_base/entra_resource_actions.csv`) or a PDF of permission documentation. Never the real role permissions. |