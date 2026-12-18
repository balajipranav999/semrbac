# Changelog

SemRBAC has been developed over roughly a year of work on semantically-aware
role-based access control. This file summarises the growth of the project, from the
first experiments to the current release.

## [Unreleased]

- Removed the optional catalogue-review tool from the package and demo.
- **UA comparison by distributions**: `compare_with_reference()` no longer compares
  synthetic `User_i` with real user *i* cell by cell (the users are not paired, so those
  numbers had no meaning). It now reports roles per user, the Jensen-Shannon distance of
  the roles-per-user histograms, the Spearman correlation of users per role, the
  Jensen-Shannon distance of role popularity and the Jaccard of co-assigned role pairs.
  The web interface, `main.py assign` and `run_ua_scenarios.py` show the new numbers.
- **Miner saves UA**: `python -m semrbac.miner` now writes `ua_<strategy>.json` (each
  user's mined roles under the fully-held rule) and `roles_per_user` in `metrics.json`.
  The mined roles and all other numbers are unchanged. With Sentence-BERT a user gets
  10.88 (Standard) and 16.79 (Global) mined roles on average, against 1.89 Azure roles.
- **Generator on AWS with a larger count**: `run_scenarios.py --platform aws-large` runs
  rag-few-shot-similar with `range` 60-80 (cap 80, 80 RAG entries, 4,096 tokens).
  Released as `data/synthetic/aws_generator-20-roles-60-80_llama3.1-8b`: precision
  0.721, recall 0.314, F1 0.438 (40-60: 0.750, 0.283, 0.411); see `docs/results.md`.
- **Docs**: `data/synthetic/DATASHEET.md` lists all 18 sub-folders of the AWS run.
- **Generator on AWS, sized for AWS policies and with RAG**: AWS policies hold 188.5
  permissions on average (Azure roles 13.9), so with the Azure counts recall could not
  pass 0.17 (`fixed` 10) or 0.29 (`range` 5-20). `run_scenarios.py --platform aws` now
  uses `fixed` 50, `range` 40-60 and `per-role-gt` (real counts from the new
  `data/aws/AWS_Role_Permission_Counts.csv`, capped at 60 by the new
  `PERMISSION_COUNT_CAP`), a namespace threshold of 0.95 (at 0.85 the real policies
  themselves would lose a third of their actions) and RAG with 60 entries. The earlier
  run with the Azure counts was removed.
- **AWS knowledge base**: `semrbac/generator/fetch_aws_actions.py` downloads the AWS
  Service Authorization Reference into `data/aws/knowledge_base/aws_service_actions.csv`
  (23,884 actions of 476 services; no policy data). New settings `KB_CONTEXT_COLUMN`
  (embed each catalogue entry with its service prefix) and `RAG_QUERY =
  "name+description"` (search with the role name too); both off by default, on for AWS.
- **Data**: `data/synthetic/aws_generator-20-roles-scenarios_llama3.1-8b` holds the
  run with AWS-sized counts (rag-few-shot-similar and zero-shot under `range`,
  `per-role-gt` and `fixed`).
- **Docs**: the generator tables of `docs/results.md` (Azure and AWS) report
  precision, recall and F1.
- **Generator on AWS**: `run_scenarios.py --platform aws` runs zero-shot, few-shot and
  few-shot-similar with the `range` and `fixed` count rules on the 20 AWS managed
  policies of `data/aws/`. **Data**: the run is released as
  `data/synthetic/aws_generator-20-roles-scenarios_llama3.1-8b` (run card, 6 scenarios);
  results in `docs/results.md` (AWS section).
- **Data**: the PDF reports of both generator releases were rebuilt from the
  rescored results (they still showed the old count-based precision and recall), and
  absolute paths in their JSON files were made relative to the repository root.
  `SHA256SUMS` now lists every file of both releases.
- **Docs**: `docs/results.md` starts with *What the measures mean*, which defines every
  generator and miner measure (precision, recall, F1, coverage, Jaccard, cohesion,
  cohesion of all roles vs of roles with 2+ permissions, single-permission roles,
  the four embeddings). The miner results keep the format of `main`: the main table
  (ground truth, modified and unmodified metric, LLM baselines) with the No
  clustering variant added; a short explanation of the steps (K-Means partition,
  FastMiner candidates, scored selection) and where Standard, Global and No
  clustering use the clusters; and the table of embedding models and the coverage
  target (grouped by embedding, modified and unmodified metric, No clustering rows),
  now from the current code; then a cohesion section that explains cohesion and
  cohesion of roles with 2+ permissions, with one table each, every method scored by
  all four embeddings. `MM_fasttext` matches the unmodified FastText run.
- **Evaluation**: `python -m semrbac.evaluate.cohesion` also scores the released LLM
  baseline roles (`data/synthetic/*_baselines_*/*/roles.json`) by default.
- **Generator precision and recall**: precision is the alignment score (total
  similarity of the matched pairs / number of pairs) and recall is the same total
  / number of real permissions; F1 is reported. They used to count pairs regardless
  of similarity, so `per-role-gt` scored 100% precision by construction. `pipeline_validation.py
  <folder>` rescores saved results from their matched pairs. **Data**: the
  validation results and summaries of
  `data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b` were rescored
  this way (the matched pairs, alignment and match F1 are unchanged) and their
  `SHA256SUMS` lines updated; `docs/results.md` shows the new numbers.
- **Miner**: `noclust` strategy (`semrbac/miner/noclust.py`; runs
  `modified_sbert_noclust`, `modified_word2vec_noclust`, `modified_glove_noclust`,
  `modified_fasttext_noclust`, `unmodified_sbert_noclust`) skips the K-Means step, so
  roles can cross the permission clusters.
- **Evaluation**: `python -m semrbac.evaluate.cohesion --embeddings word2vec glove sbert`
  scores the cohesion of saved miner roles and the ground truth with other embeddings.
- **Generator**: per-role counts "from the ground truth" are read from a
  separate counts file (`COUNTS_FILE`, `role,count`;
  `data/azure/Azure_Role_Permission_Counts.csv`), so generation never opens
  the ground-truth permissions. The web UI asks for this file and shows an
  example of its format.
- **Docs**: a 5-minute walkthrough video of the generator web UI
  (`docs/videos/generator_walkthrough.mp4`), linked from the UI guide.
- **Name**: the generator is called *RBAC Role Permission Generator* everywhere in
  the repository (READMEs, docs, datasheet, citation, package metadata); the UA
  generator (synthetic users) is described as an optional add-on, not in titles.
- **Generator web UI**: renamed *RBAC Role Permission Generator*, since the roles are
  given and only their permissions are generated (tab *Generated permissions*,
  button *Generate permissions*). Synthetic users (UA)
  are an optional add-on at the end of the page, off by default. The permissions
  of every role of the roles file are generated (`NUM_ROLES` now defaults to 0 = all); the
  number-of-roles slider is gone.
  *Example file* shows the example file exactly as it is, with a download; the
  columns are explained in the help of each upload field. The role-descriptions
  example has only `role,description`.

## [1.0.0] - 2026-11-30

First tagged release (`v1.0.0`), published at
<https://github.com/balajipranav999/semrbac>. One installable package
(`pip install -e .`) bringing all parts of the project together, with
documentation, tests and a demo.

- **Data**
  - `data/azure/`: Azure RBAC dataset with role and permission descriptions,
    user-role assignments, a knowledge base built from the catalogue of
    Microsoft Entra actions (913 actions, no role data; `fetch_entra_actions.py`
    refreshes it), the earlier Graph permissions knowledge base, a datasheet
    and checksums. Before the release, 4 actions on tenant-defined permission
    grant policies (which named the source tenant) were removed from the
    knowledge base, and `fetch_entra_actions.py` now drops such actions; none
    of them had been retrieved for any role, so every released prompt and
    result is unchanged (checked for all 115 roles).
    The generator's few-shot examples are read from their own file,
    `Azure_Example_Roles.csv` (the same rows as the ground truth
    `Azure_Permission_Assignment.csv`, identical checksum), so they can be
    replaced without touching the ground truth; prompts and results are unchanged.
  - `data/aws/`: AWS dataset (managed policies, IAM actions and policy
    descriptions) with a datasheet and checksums.
  - `data/synthetic/`: the saved LLM outputs (`llama3.1:8b`) behind the
    reported numbers: every PA generator scenario on all 115 roles, and the LLM miner
    baselines with all prompts and answers, with a datasheet and checksums.
- **Semantic role miner** (`semrbac/miner/`): permission embeddings (SBERT,
  GloVe, FastText, Word2Vec), K-Means split, FastMiner candidates, delta-approx
  selection with three metrics (modified, modified without a coverage target,
  and the unmodified coverage-only baseline), Standard and Global strategies,
  and evaluation. Run from the command line with named runs
  (`--run modified_sbert`, `--run unmodified_sbert`, listed in
  `configs/miner.json`); the functions match the original experiment notebooks
  (`MM_*`, `UM_*`) kept in `legacy/`.
- **Baselines** (`semrbac/baselines/`): LLM and LLM-with-UPA role
  design (runs in `configs/baselines.json`), scored by the same code as
  the miner against the ground truth (Azure's own roles). LLM runs save every
  prompt and answer; `--saved-answers` scores them without a model.
- **PA generator** (`semrbac/generator/`, role-permission assignment): platform-independent LLM
  generation (zero-shot, few-shot, RAG and RAG few-shot prompts), namespace
  building, and a separate validation step with
  PDF reports. Generation reads no ground truth: the number of permissions per
  role is a setting (model decides, fixed, range or per role), and RAG is optional. The
  knowledge base is a list of permission entries (name and description) from
  a CSV catalogue or documentation; the prompt shows only their text.
  Validation adds match precision, recall and F1 (pairs with similarity ≥ 0.7)
  next to the alignment score. Streamlit app with PA generator, PA validation,
  UA generator and knowledge-base sections. `run_scenarios.py` generates and validates every
  strategy and count rule in one go (all 115 roles by default; `--revalidate` scores saved role maps again).
  Few-shot example roles are drawn at random (seed 42) or, with
  `FEW_SHOT_SELECTION = "similar"`, are the roles whose descriptions are
  closest in meaning to the role being generated; `run_scenarios.py` runs both
  (`few-shot-similar`, `rag-few-shot-similar`). `"random-unseeded"` draws them
  without a seed, as in the original study (`few-shot-noseed`,
  `rag-few-shot-noseed`; the LLM seed is kept). Example roles are now always
  shown with their description, also when only the first N roles are generated.
- **UA generator** (`semrbac/generator/pipeline_assignment.py`, user-role
  assignment): the UA part of the rbac-project prototype.
  671 synthetic users by default (as many as the Azure users who hold a role)
  get the generated roles (UA), grouped by Sentence-BERT role
  similarity (Affinity Propagation or a fixed number of groups) and drawn
  "spread" or "cohesive", or assigned by the language model; the permissions
  of each user follow (UPA = UA x PA). The files use the format of the Azure
  data, so the miner can run on them. The result is compared with the Azure
  user-role assignment data cell by cell, as in the prototype. `main.py assign`, and a third section and
  tab in the web UI. A `random` method is the baseline. `run_ua_scenarios.py`
  runs every UA scenario (role map x UA method: every generated role map and
  the real permissions of the same roles) over several seeds, and mines roles from each set of
  synthetic users. The LLM prompt is fitted to the model's context, so
  all 115 roles can be assigned.
- **Results** (`docs/results.md`): every PA scenario on all 115 roles, the
  UA scenarios and how to run them, and every miner baseline on the Azure data.
- The annotator has `azure_eval` and `aws_eval` runs under a second
  encoder (`all-mpnet-base-v2`), and `run_scenarios.py --seed` repeats the
  generator with other seeds.
- **Role annotator** (`semrbac/annotate/`): reviews an existing role
  catalogue with cohesion, purpose alignment, HIGH/MID/LOW tiers and review
  flags.
- **Evaluation** (`semrbac/evaluate/`): coverage, Jaccard mapping to the
  ground truth and cohesion for any set of roles, plus sanity checks
  (single-permission roles, roles nobody holds).
- **Demo** (`demo/`): Streamlit demo that runs without an API key or model
  download.
- **Documentation**: a README in every folder; each component's guide sits
  next to its code in `semrbac/`.
- **Settings**: each component has a `Config` class (every setting with its
  default) and one JSON file of the paper's named runs in `configs/`; `--run`,
  `--run all` and `--list` on every command line. Each run saves the settings
  it used as `config.json` next to its results.
- **Tests**: pytest suite for the miner, evaluation, annotator, generator,
  named runs and data checksums.
- Exact dependency versions in `pyproject.toml`, with extras (`embeddings`,
  `llm`, `generator`, `demo`, `dev`, `all`).

## Combined

- Semantic role miner and role generator brought into one repository.
- One shared copy of the Azure data used by both.
- Licences (Apache-2.0 for code, CC BY 4.0 for data), citation file,
  contribution and governance notes.

## Earlier work

- **Semantic role mining experiments**: notebooks comparing embedding models
  (SBERT, GloVe, FastText, Word2Vec) and modified versus unmodified metrics on
  the Azure data.
- **LLM role generator**: the role-generation pipeline, its knowledge base and
  validation, and the Streamlit app.
- **Azure dataset**: collection of Azure roles, permissions, descriptions and
  user assignments used throughout the project.
