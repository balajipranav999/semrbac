# Role generator

The generator asks a language model to write the permissions of each role from its name and description. It works for any platform: give it a roles CSV and, if you want, example roles and a permission reference. **Generation and validation are separate.** Generation reads no ground-truth permissions (only the optional `per-role` mode can take the number of permissions of each role from it). Validation is an optional second step that compares the result with real roles.

Install with `pip install -e ".[generator]"` and run from the repository root:

| Command | Purpose |
|---|---|
| `streamlit run semrbac/generator/app.py` | Web UI: generate, validate, inspect or build the knowledge base |
| `python semrbac/generator/main.py` | Generate, then validate, with the settings in `config.py` |
| `python semrbac/generator/main.py generate` | Generation only (reads no ground truth) |
| `python semrbac/generator/main.py validate` | Validate the saved role maps; `--generated my_roles.json` validates any role map |
| `python semrbac/generator/main.py build-kb` | (Re)build the knowledge base from `KB_SOURCE_FILE` |
| `python semrbac/generator/run_scenarios.py` | Every scenario (4 strategies x 4 count rules), generated and validated; `--roles`, `--model`, `--only`, `--out` |
| `python semrbac/generator/test.py` | Several models x several runs (`MODELS_TO_TEST`) |
| `python semrbac/generator/analyse_test_results.py` | Mean and spread per model |

Results go to `outputs/generator/` (the web UI uses one folder per browser session in `outputs/generator/app/`, `test.py` uses `outputs/generator/Experiment_Results/`). The defaults run on the Azure data in `data/azure/`. The released runs are in `data/synthetic/`; the results of every scenario are in [docs/results.md](../../docs/results.md).

**Web UI guide:** [docs/generator_ui_guide.md](../../docs/generator_ui_guide.md) explains every screen step by step.

## Inputs

| Input | Needed for | Format |
|---|---|---|
| Roles (`ROLES_FILE`) | always | CSV: role name, description, and optionally a `count` column (permissions per role, for `per-role` mode) |
| Example roles (`EXAMPLES_FILE`) | `few-shot`, `rag-few-shot` | CSV: role, permission description. A few roles are shown per prompt to set the style; the role being generated is never shown as its own example. |
| Knowledge base (`KB_SOURCE_FILE`) | `rag`, `rag-few-shot` | PDF documentation or a CSV permission catalogue (name, description) |
| Ground truth (`GROUND_TRUTH_FILE`) | validation only | CSV: role, permission description. Role names must match the roles file. |

Column names are matched case-insensitively (`role`, `role name`, `description`, `permission description`, ...); otherwise the first column is the role and the last the description. `PLATFORM_NAME` (e.g. `AWS IAM`) optionally names the platform in the prompt; by default it is empty, so the prompt names no platform or vendor.

## Generation (no ground truth)

| Step | Action | Code |
|---|---|---|
| Prompt | Role name and description, the count rule, and depending on the strategy: example roles and/or the `RAG_TOP_K` knowledge-base entries closest to the role description | `llm_generator.py` |
| Draft | The model answers with one permission per line; the reply is cleaned and saved as `drafts/<role>.txt`, the prompt as `drafts/<role>.prompt.txt` | `pipeline_generation.py` |
| De-duplicate | Drafts of all roles are pooled; drafts with Sentence-BERT cosine ≥ `DEDUPLICATION_THRESHOLD` form a group and the shortest wording is kept: the **namespace** (`canonical_permission_namespace.csv`) | `pipeline_generation.py` |
| Standardise | Each draft is replaced by its closest namespace entry, so one permission has one wording in every role: the **role map** (`final_role_permission_map.json`) | `pipeline_generation.py` |

The settings of the run are saved to `generation_settings.json`.

**Strategies** (`GENERATION_STRATEGY`):

| Strategy | The prompt adds |
|---|---|
| `zero-shot` | nothing: role name and description only |
| `few-shot` | `FEW_SHOT_ROLES` example roles with `FEW_SHOT_PERMISSIONS` permissions each |
| `rag` | the closest knowledge-base entries |
| `rag-few-shot` (default) | both |

### The prompt

Every prompt has the same parts; the strategy decides which blocks are included. With `rag-few-shot` and the range rule (blocks in `[...]` are filled per role):

```text
You are a cloud architect who designs role-based access control (RBAC).

Task: list the permissions that the role "[role name]" needs. Write each permission as a short,
human-readable description of one thing the role holder can do.

Role description: "[role description]"

--- EXAMPLE ROLES (follow their style and level of detail; do not copy them) ---       few-shot, rag-few-shot
Role: [another role]
Description: "[its description]"
Permissions:
- [its permission]
...
--- END OF EXAMPLES ---

--- PERMISSION REFERENCE (from the documentation; use it to stay factual,               rag, rag-few-shot
and leave out entries the role does not need) ---
- [knowledge-base entry closest to the role description]
...
--- END OF REFERENCE ---

Rules:
- Write between 5 and 20 permissions.                                                   depends on the count rule
- Base every permission on the role description and the reference. Do not invent capabilities.
- Write in plain words, like the reference. Do not copy API names or identifiers.     rag, rag-few-shot
- Answer with the list only: one permission per line, each starting with "- ".
```

- The prompt names no vendor or organisation. `PLATFORM_NAME`, if set, adds "The roles are for [platform]." to the first line. The released runs in `data/synthetic/` were made with the earlier opening "You are an access-control expert for Microsoft Entra ID (Azure)."; their exact prompts are saved next to each draft.
- Example roles (`FEW_SHOT_ROLES`, default 2, with up to `FEW_SHOT_PERMISSIONS` permissions each) are drawn at random (seed `RANDOM_SEED`) from `EXAMPLES_FILE`; the role being generated is never one of them.
- The reference holds the `RAG_TOP_K` (default 25) knowledge-base entries closest to the role description, as plain text, without action names.
- The count line is "Write exactly N permissions." (`fixed`, `per-role`), "Write between MIN and MAX permissions." (`range`) or "Write as many permissions as the role needs, and no more than MAX. Do not pad the list." (`auto`).
- The exact prompt of every role is saved as `drafts/<role>.prompt.txt`; the web UI shows it under **Preview prompt** before anything is sent.

**Permissions per role** (`PERMISSION_COUNT_MODE`):

| Mode | The prompt asks for | Settings |
|---|---|---|
| `auto` (default) | as many as the role needs, at most the maximum | `PERMISSION_COUNT_MAX` |
| `fixed` | exactly N | `PERMISSION_COUNT` |
| `range` | between a minimum and a maximum | `PERMISSION_COUNT_MIN`, `PERMISSION_COUNT_MAX` |
| `per-role` | exactly the number given for that role; roles without one as in `auto` | `PERMISSION_COUNT_SOURCE`, `PERMISSION_COUNTS` |

In `per-role` mode the numbers come from `PERMISSION_COUNT_SOURCE`:

| Source | Numbers |
|---|---|
| `roles-file` (default) | the `count` column of the roles file |
| `ground-truth` | the number of permissions of each role in `GROUND_TRUTH_FILE` (counts only, as in the original study) |
| `manual` | `PERMISSION_COUNTS`, a `{role: count}` dict |

If `PERMISSION_COUNTS` is set it is used as given; the web UI does this after you edit the numbers in its roles table. With `ground-truth` the model is told the number of real permissions of each role, so the run is not fully independent of the ground truth; `generation_settings.json` records this as `USES_GROUND_TRUTH_COUNTS`. In every other mode generation reads nothing from the ground truth.

Longer replies are cut at the maximum (or at N).

**Language models** (`LLM_PROVIDER`, `LLM_MODEL_NAME`):

| Provider | Default model | Needs |
|---|---|---|
| `ollama` | `llama3.1:8b` | Ollama running locally; `ollama pull <name>` first |
| `openai` | `gpt-4o-mini` | `OPENAI_API_KEY` |
| `gemini` | `gemini-2.5-flash` | `GEMINI_API_KEY` |

With `auto` (the default in `config.py`), a model name containing `gpt` uses OpenAI, one containing `gemini` uses Gemini, and any other name Ollama. The web UI has a provider choice and finds out whether Ollama is running. It reads API keys from the app secrets or the environment, or asks for one in the sidebar and keeps it for the session only.

Ollama calls also pass `RANDOM_SEED`, `LLM_MAX_TOKENS` (6144, an output cap that stops a model that keeps repeating itself) and `LLM_CONTEXT` (8192 tokens; Ollama's default of 4096 is too small for roles with 50+ permissions).

## Knowledge base (optional)

A list of permission entries `{"name", "text"}` with one Sentence-BERT vector each. Built by `knowledge_base_builder.py`:

| Source | `KB_MODE` | Kept entries |
|---|---|---|
| PDF with permission tables (e.g. the Microsoft Graph permissions reference) | `permissions` | One entry per permission: its name, display text and description. Identifiers, consent flags, request examples and every other page are skipped. |
| Any PDF | `text` | Windows of `KB_CHUNK_SIZE` sentences (`KB_CHUNK_OVERLAP` shared) |
| PDF | `auto` (default) | `permissions` if permission tables are found, else `text` |
| CSV catalogue | | One entry per row (name and description columns) |

`KB_PAGES` (e.g. `"1-336"`) limits the pages read. The prompt shows only each entry's text, not its name, and asks the model not to copy identifiers.

**Bundled knowledge base** (`data/azure/knowledge_base/`, `KB_SOURCE_FILE`): the 917 Microsoft Entra resource actions, read from the Microsoft Graph API by `fetch_entra_actions.py` (`az login` first, or set `GRAPH_TOKEN`). It lists the operations available on the platform, not the roles that perform them, so it holds no ground truth. Its wording is the platform's own, which is also the wording of the ground truth: RAG contributes that shared vocabulary. The earlier knowledge base (765 Graph permissions from `graph-api.pdf`, pages 1-336) is kept; its wording is that of Graph API scopes, and RAG with it scored below few-shot.

Do not build a knowledge base from the ground-truth file, or from documentation that lists each role's permissions: the model would see the answers.

## Validation (reads the ground truth)

For each role in both the role map and the ground truth, the generated and the real permissions are embedded with Sentence-BERT and every pair is compared by cosine similarity. The Hungarian method (linear sum assignment) picks the one-to-one pairing with the highest total similarity. The results go to `validation_results_<strategy>.json`, with a PDF report.

| Number | Meaning |
|---|---|
| Alignment score | Mean similarity of the matched pairs: the closeness in meaning of the generated permissions to the real ones |
| Precision, recall | Matched pairs / generated permissions, matched pairs / real permissions |
| Generated / real per role | Mean list lengths. Pairs are matched without a similarity cut-off, so precision and recall mostly follow these lengths. With `per-role-gt` (the model is told the real count) precision is 100% by construction; with `range` it drops for roles whose real list is shorter than `PERMISSION_COUNT_MIN`. |
| Match precision, recall, F1 | The same, counting only pairs with similarity ≥ `MATCH_THRESHOLD` (0.7). Longer lists raise the alignment score (more chances of a close pair) but lower match precision, so read the two together. |
| Keyword Jaccard | Overlap of the top `TOP_N_KEYWORDS` TF-IDF words of all generated vs all real permissions |
| JS divergence | Jensen-Shannon divergence of the word distributions (lower = closer) |
| Reuse rate | Role-permission assignments / distinct permissions |

## Hosting the web UI (Streamlit Community Cloud)

1. On [share.streamlit.io](https://share.streamlit.io), sign in with a GitHub account that can read this repository, and choose **Create app**, then **Deploy a public app from GitHub**.
2. Repository: this repository. Branch: `main`. Main file path: `semrbac/generator/app.py`. App URL: the subdomain you want, e.g. `rbacgenerator`. A subdomain that is already in use must first be freed, by deleting the old app or changing its URL in its settings.
3. **Advanced settings**: Python 3.12. Under **Secrets**, add the key(s) of the providers you want to offer:
   ```toml
   OPENAI_API_KEY = "sk-..."
   GEMINI_API_KEY = "..."
   ```
   Without secrets, every visitor enters their own key in the sidebar.
4. **Deploy**. The packages come from `semrbac/generator/requirements.txt` (CPU-only PyTorch). The Sentence-BERT model is downloaded on the first run.

Ollama cannot run on Community Cloud; use OpenAI or Gemini there. Every browser session writes to its own folder, which is removed after a day. The app's file system is reset whenever the app restarts, so download the results you want to keep.

## Files

```
semrbac/generator/
├── app.py                      web UI (Streamlit)
├── config.py                   every setting, with its default
├── main.py                     command line: generate, validate, build-kb
├── llm_generator.py            prompts and the Ollama / OpenAI / Gemini back-ends
├── pipeline_generation.py      drafts, namespace, standardisation
├── pipeline_validation.py      Hungarian matching and metrics
├── report_generator.py         PDF report
├── knowledge_base_builder.py   knowledge base from a PDF or CSV
├── utils_data.py               reading CSVs, the knowledge base and model replies
├── requirements.txt            packages of the web UI, for hosting
├── test.py                     several models x several runs
└── analyse_test_results.py     summary of test.py
```

The original scripts are kept unchanged in [legacy/RBAC_Generator/](../../legacy/RBAC_Generator/). There, generation and validation were one step, and the model was told the real number of permissions of each role. By default, the few-shot examples here still come from the Azure role-permission file (never the role being generated); for fully independent generation, point `EXAMPLES_FILE` at another source or use `zero-shot` / `rag`.
