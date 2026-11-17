# Role generator

The generator uses a language model to draft permissions for every role, builds a shared permission vocabulary (the namespace), and validates the result against real roles. The scripts are in [semrbac/generator/](../semrbac/generator/). Install with `pip install -e ".[generator]"` and run from the repository root:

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
| 1 Inputs | **Roles CSV** (`Azure_Roles_Description.csv`): role name and description; the description tells the model the role's purpose and is also the search query. **Permissions CSV** (`Azure_Permission_Assignment.csv`): the target number of permissions and the example roles; the role's own rows are held out and only used to score it. **Microsoft Graph API PDF**: documentation, no role data. | `config.py`, `utils_data.py` |
| 2 Knowledge base | Built once, from the PDF only. PyMuPDF reads every page; NLTK splits the text into sentences; a sliding window joins them into chunks (chunks of 100 characters or fewer are dropped); Sentence-BERT embeds every chunk. Stored as a chunks file (JSON) and an embeddings file (NPY). | `knowledge_base_builder.py` |
| 3 Generate drafts | For each role: **search** (the description is embedded and compared with every chunk), **read** (the best chunks' text), **build the prompt** (role name and description, the chunks, example roles, the target count), **call the model** (the reply is cleaned to one permission per line and saved as `{role}.txt`). | `llm_generator.py`, `pipeline_namespace.py` |
| 4 De-duplicate | Drafts of all roles are pooled and exact repeats removed. Sentence-BERT embeds each draft; drafts with cosine ≥ 0.85 (`DEDUPLICATION_THRESHOLD`) form a group and the shortest wording is kept; drafts in no group are kept as they are. Saved as the **namespace** CSV. | `pipeline_namespace.py` |
| 5 Standardise | Each draft is replaced by its nearest namespace entry (largest cosine, no minimum), so roles that mean the same thing share one wording. Repeats within a role are removed; the role-to-permissions map is saved as JSON. | `pipeline_namespace.py` |
| 6 Validate | For each role, the generated list and the real (held-out) list are embedded and every pair compared by cosine similarity. The Hungarian method (linear sum assignment) picks the one-to-one pairing with the highest total similarity. **Alignment score** = mean similarity of the pairs; **precision** = pairs / generated; **recall** = pairs / real; plus permission reuse and a PDF report. | `pipeline_validation.py`, `report_generator.py` |

**Prompting strategies** (`GENERATION_STRATEGY`): `few-shot` (example roles only), `rag` (the 5 closest chunks), `rag-few-shot` (hybrid, the default: the 7 closest chunks and 2 example roles with 2 permissions each). One model serves all three, so only the prompt changes.

**Illustrative prompt layout for one role (hybrid):**

```
SYSTEM         You are an Azure RBAC expert. List the Microsoft Entra ID
               permissions this role should have.
ROLE           Helpdesk Administrator
DESCRIPTION    Can reset passwords for non-administrators ...
DOCUMENTATION  [1] "... lets an app reset the passwords of users ..."
               [2] "... password reset for non-admin users ..."   ... [7]
EXAMPLE ROLES  <other role A>: <permission>, <permission>
               <other role B>: <permission>, <permission>
TASK           Write N permissions for this role, one per line.
```

**Reading the scores.** Validation uses no threshold: the shorter list always finds partners, so precision and recall mostly reflect the list lengths. The alignment score carries the meaning.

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
git clone https://github.com/bits-hyd-semrbac/semrbac.git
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
├── knowledge_base_builder.py   RAG: PDF parser and embedder
├── llm_generator.py            LLM interface (Ollama / OpenAI / Google)
├── main.py                     command-line entry point (one run)
├── pipeline_namespace.py       namespace creation and standardisation
├── pipeline_validation.py      validation logic and metrics
├── report_generator.py         PDF reports
├── test.py                     multi-model experiment runner
├── analyse_test_results.py     experiment aggregator
└── utils_data.py               data loading
```

## Usage

**Web UI.** `streamlit run semrbac/generator/app.py`. Upload the role and permission CSVs and the RAG PDF, choose the strategy and the model, run the pipeline and download the reports.

**Command line, one run.** `python semrbac/generator/main.py` uses the settings in `config.py`.

**Several models.** `python semrbac/generator/test.py` repeats the run for every model in `MODELS_TO_TEST`; `python semrbac/generator/analyse_test_results.py` summarises the results.

## Metrics

Alignment score, precision, recall, Jaccard index, Jensen-Shannon divergence (JSD) and permission reuse rate.

## Input file formats

| File | Columns |
|---|---|
| Role descriptions (CSV) | **Role Name, Description** |
| Permission assignments (CSV) | **Role Name, Permission Description** |
| RAG source (PDF) | a standard PDF document, e.g. the Microsoft Graph API documentation |