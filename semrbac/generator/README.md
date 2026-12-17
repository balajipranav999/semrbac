# RBAC Role Permission Generator

Synthetic RBAC data from role descriptions:

- **RBAC Role Permission Generator** (PA, role-permission assignment): a language model writes the permissions of each role from its name and description. It works for any platform: give it a roles CSV and, if you want, example roles and a permission reference. **Generation and validation are separate.** The RBAC Role Permission Generator reads no ground-truth permissions (only the `per-role` mode can take the number of permissions of each role from it). PA validation is a separate step that compares the result with real roles.
- Optional add-on, the **UA generator** (user-role assignment): gives synthetic users roles from a role map (the generated one, or any other) and builds the permissions each user holds (UPA = UA x PA). The result is compared with the Azure user-role assignment data.

Install with `pip install -e ".[generator]"` and run from the repository root:

| Command | Purpose |
|---|---|
| `streamlit run semrbac/generator/app.py` | Web UI: RBAC Role Permission Generator, PA validation, UA generator, inspect or build the knowledge base |
| `python semrbac/generator/main.py` | RBAC Role Permission Generator, PA validation, then UA generator, with the settings in `config.py` |
| `python semrbac/generator/main.py generate` | RBAC Role Permission Generator only (reads no ground truth) |
| `python semrbac/generator/main.py validate` | PA validation of the saved role maps; `--generated my_roles.json` validates any role map |
| `python semrbac/generator/main.py assign` | UA generator: give synthetic users the generated roles (UA, UPA); `--generated`, `--users`, `--method cluster\|llm\|random`, `--reference file\|none` |
| `python semrbac/generator/main.py build-kb` | (Re)build the knowledge base from `KB_SOURCE_FILE` |
| `python semrbac/generator/run_scenarios.py` | Every PA scenario (strategy x count rule), generated and validated; `--roles`, `--model`, `--only`, `--out`, `--revalidate` |
| `python semrbac/generator/run_ua_scenarios.py --scenarios <run_scenarios folder>` | Every UA scenario (role map x UA method, below), several seeds, compared with the Azure user-role assignment data; the role miner runs on the synthetic users |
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
| Permission counts (`COUNTS_FILE`) | `per-role` mode with source `ground-truth` | CSV: role, count. Only the number of permissions of each real role; no permissions. |

Column names are matched case-insensitively (`role`, `role name`, `description`, `permission description`, ...); otherwise the first column is the role and the last the description. `PLATFORM_NAME` (e.g. `AWS IAM`) optionally names the platform in the prompt; by default it is empty, so the prompt names no platform or vendor.

## RBAC Role Permission Generator (no ground truth)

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
- Example roles (`FEW_SHOT_ROLES`, default 2, with up to `FEW_SHOT_PERMISSIONS` permissions each) come from `EXAMPLES_FILE`; the role being generated is never one of them. `FEW_SHOT_SELECTION` decides which: `random` (default) draws them at random (seed `RANDOM_SEED`); `random-unseeded` draws them without a seed, so they change on every run (as in the original study; the prompts saved next to the drafts show which were used); `similar` takes the roles whose descriptions are closest in meaning (Sentence-BERT cosine similarity) to the description of the role being generated.
- The reference holds the `RAG_TOP_K` (default 25) knowledge-base entries closest to the role description, as plain text, without action names. `RAG_QUERY = "name+description"` searches with "role name: description" instead. For a CSV catalogue, `KB_CONTEXT_COLUMN` (for example `service`) puts that column before each entry when it is embedded (`dynamodb: Grants permission to ...`), so a search for a service finds its actions even when their text does not name it; the prompt still shows the plain text. The AWS runs use both (`run_scenarios.py --platform aws`).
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
| `ground-truth` | the number of permissions of each real role, from `COUNTS_FILE` (`role,count`; `data/azure/Azure_Role_Permission_Counts.csv` by default), as in the original study |
| `manual` | `PERMISSION_COUNTS`, a `{role: count}` dict |

If `PERMISSION_COUNTS` is set it is used as given; the web UI does this after you edit the numbers in its roles table. With `ground-truth` the model is told the number of real permissions of each role, so the run is not fully independent of the ground truth; `generation_settings.json` records this as `USES_GROUND_TRUTH_COUNTS`. Generation never opens `GROUND_TRUTH_FILE`: the numbers come from the separate counts file, which holds no permissions.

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

**Bundled knowledge base** (`data/azure/knowledge_base/`, `KB_SOURCE_FILE`): the 913 Microsoft Entra resource actions, read from the Microsoft Graph API by `fetch_entra_actions.py` (`az login` first, or set `GRAPH_TOKEN`). It lists the operations available on the platform, not the roles that perform them, so it holds no ground truth. Its wording is the platform's own, which is also the wording of the ground truth: RAG contributes that shared vocabulary. The earlier knowledge base (765 Graph permissions from `graph-api.pdf`, pages 1-336) is kept; its wording is that of Graph API scopes, and RAG with it scored below few-shot.

Do not build a knowledge base from the ground-truth file, or from documentation that lists each role's permissions: the model would see the answers.

## PA validation (reads the ground truth)

For each role in both the role map and the ground truth, the generated and the real permissions are embedded with Sentence-BERT and every pair is compared by cosine similarity. The Hungarian method (linear sum assignment) picks the one-to-one pairing with the highest total similarity, so a role with $n_G$ generated and $n_R$ real permissions gets $\min(n_G, n_R)$ pairs; $S$ is the sum of their similarities. The results go to `validation_results_<strategy>.json`, with a PDF report.

| Number | Formula | Meaning |
|---|---|---|
| Precision (= alignment score) | $S / \min(n_G, n_R)$ | Mean similarity of the matched pairs: the closeness in meaning of the generated permissions to the real ones |
| Recall | $S / n_R$ | A real permission left without a partner adds 0 to $S$, so missing permissions lower recall |
| F1 | $2PR / (P + R)$ | Per role. For a run, precision and recall are averaged over the roles and F1 is computed from the two averages, so it lies between them (the mean of the per-role F1 is saved as `mean_role_f1`) |

Earlier versions counted every matched pair as 1 whatever its similarity (precision = pairs / generated, recall = pairs / real), so with `per-role-gt` precision was 100% by construction. `python semrbac/generator/pipeline_validation.py <results file or folder>` rescores saved results with the current formulas, without embedding anything again.

`run_scenarios.py --revalidate` validates the saved role maps again without calling the model.

## Optional: UA generator (synthetic users)

The UA part of the rbac-project prototype. It gives `NUM_USERS` synthetic users (default 671, as many as the Azure users who hold a role) roles from a role map (by default the generated one) and builds the permissions each user holds. Code: `pipeline_assignment.py`; results in `outputs/generator/assignment/`.

| Step | Action | Output |
|---|---|---|
| Similarity | Every permission is embedded with Sentence-BERT; two roles are as similar as the mean cosine similarity of all pairs of their permissions | `role_similarity.csv` |
| Groups | Roles are grouped by that similarity: Affinity Propagation (`UA_NUM_CLUSTERS = 0`, as in the prototype) or average-linkage clustering into `UA_NUM_CLUSTERS` groups | `role_clusters.csv` |
| Assign | Each user gets `MIN_ROLES_PER_USER` to `MAX_ROLES_PER_USER` roles (`UA_METHOD`, below). With `UA_COVER_ALL_ROLES` every role then goes to at least one user, if the limits allow | `user_assignment.csv`, `ua_matrix.csv` |
| UPA | UA x PA: a user holds a permission if one of their roles grants it | `user_permission_assignment.csv` |

| `UA_METHOD` | Users get their roles |
|---|---|
| `cluster` (default) | at random, guided by the groups. `UA_CLUSTER_MODE` `spread` (default, the prototype): from different groups first; `cohesive`: from one group first, like one job area |
| `llm` | from the language model, which reads the roles with up to `UA_PROMPT_PERMISSIONS` permissions each and assigns `UA_LLM_BATCH_SIZE` users per prompt, under the prototype's rules (at least / at most N roles, every role used, only listed names). Unknown names are dropped and the limits enforced; the fixes are counted in the summary. If the roles do not fit in the model's context (`LLM_CONTEXT`), fewer permissions per role are shown (down to the names only). Prompts and answers are saved in `assignment/llm/` |
| `random` | uniformly at random, ignoring meaning: the baseline for the other two |

`user_assignment.csv` (`UserPrincipalName`, `DirectoryRoles`) and `permission_assignment.csv` (`role`, `permission(action)`, `description`) have the format of `data/azure/`, so the role miner runs on the synthetic users: add a run with `"USERS_FILE": "outputs/generator/assignment/user_assignment.csv"` and `"PERMISSIONS_FILE": "outputs/generator/assignment/permission_assignment.csv"` to `configs/miner.json`.

**Comparison with the Azure user-role assignment data** (`UA_REFERENCE_FILE`, default `data/azure/Azure_User_Assignment.csv`, available on request; without it the comparison is skipped). Synthetic and real users are not paired, so the comparison uses distributions, over the roles found in both files: mean roles per user and the share of users with two or more roles; the Jensen-Shannon distance of the roles-per-user histograms (0 = the same); the Spearman correlation of users per role; the Jensen-Shannon distance of the share of assignments per role; and the Jaccard of the role pairs that some user holds together. Written to `assignment_summary.json`.

Changes from the prototype: the role similarity is the same number, computed without the pair-by-pair loop; Affinity Propagation is given the similarity (the prototype passed 1 - similarity); the order of the groups is shuffled for every user (the prototype always started with the first group); and a fixed number of groups is honoured.

### UA scenarios

As the RBAC Role Permission Generator has scenarios (strategy x count rule), the UA generator has scenarios: **role map x UA method**, run by `run_ua_scenarios.py`.

| Part | Values |
|---|---|
| Role map | every PA scenario's `final_role_permission_map.json` in the `--scenarios` folder, plus `ground-truth` (the real permissions of the same roles) |
| UA method | `random`, `cluster-spread`, `cluster-cohesive`, `llm` |
| Users | 671 (as many as the Azure users who hold one of the roles), 1 to 3 roles each (`--users`, `--min-roles`, `--max-roles`) |
| Seeds | 42-46 for `random` and the cluster methods (averaged); `llm` once (seed 42) |

Every UA scenario is compared with the Azure user-role assignment data (roles-per-user distance, users-per-role Spearman, co-assigned role pairs), and the semantic role miner runs on its synthetic users (coverage, Jaccard to the planted roles, cohesion). Results: one folder per `<role map>/<method>/seed_<n>/`, and `summary.md`.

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
├── main.py                     command line: generate, validate, assign, build-kb
├── llm_generator.py            prompts and the Ollama / OpenAI / Gemini back-ends
├── pipeline_generation.py      RBAC Role Permission Generator: drafts, namespace, standardisation
├── pipeline_validation.py      PA validation: Hungarian matching and metrics
├── pipeline_assignment.py      UA generator (UA, UPA) and the comparison with the Azure UA data
├── report_generator.py         PDF report
├── knowledge_base_builder.py   knowledge base from a PDF or CSV
├── utils_data.py               reading CSVs, the knowledge base and model replies
├── requirements.txt            packages of the web UI, for hosting
├── test.py                     several models x several runs
├── analyse_test_results.py     summary of test.py
├── run_scenarios.py            every PA scenario (strategy x count rule)
└── run_ua_scenarios.py         every UA scenario (role map x UA method)
```

The original scripts are kept unchanged in [legacy/RBAC_Generator/](../../legacy/RBAC_Generator/). There, generation and validation were one step, and the model was told the real number of permissions of each role. By default, the few-shot examples come from `data/azure/Azure_Example_Roles.csv`, which has the same rows as the ground truth (never the role being generated); for fully independent generation, replace that file with roles from another source or use `zero-shot` / `rag`.
