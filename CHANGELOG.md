# Changelog

SemRBAC has been developed over roughly a year of work on semantically-aware
role-based access control. This file summarises the growth of the project, from the
first experiments to the current release.

## [Unreleased]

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
