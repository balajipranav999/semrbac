# Changelog

SemRBAC has been developed over roughly a year of work on semantically-aware
role-based access control. This file summarises the growth of the project, from the
first experiments to the current release.

## Current release

One installable package (`pip install -e .`) bringing all parts of the project
together, with documentation, tests and a demo.

- **Data**
  - `data/azure/`: Azure RBAC dataset with role and permission descriptions,
    user-role assignments, a knowledge base built from the catalogue of
    Microsoft Entra actions (917 actions, no role data; `fetch_entra_actions.py`
    refreshes it), the earlier Graph permissions knowledge base, a datasheet
    and checksums.
  - `data/aws/`: AWS dataset (managed policies, IAM actions and policy
    descriptions) with a datasheet and checksums.
  - `data/synthetic/`: the saved LLM outputs (`llama3.1:8b`) behind the
    reported numbers: three prompting strategies on 30 roles, and the LLM miner
    baselines with all prompts and answers, with a datasheet and checksums.
- **Semantic role miner** (`semrbac/miner/`): permission embeddings (SBERT,
  GloVe, FastText, Word2Vec), K-Means split, FastMiner candidates, delta-approx
  selection, Standard and Global strategies, and evaluation. Run from the
  command line with named runs (`--run modified_sbert`, listed in
  `configs/miner.json`); the functions match the
  original experiment notebooks kept in `legacy/`. As in those experiments,
  it is compared with the unmodified metric and Azure's own roles.
- **Baselines** (`semrbac/baselines/`): the unmodified (coverage-only) metric
  (runs `unmodified_*`, in `configs/baselines.json`) and LLM and LLM-with-UPA
  role mining, all scored by
  the same code as the miner against the ground truth (Azure's own roles). LLM
  runs save every prompt and answer; `--saved-answers` scores them without a model.
- **Role generator** (`semrbac/generator/`): platform-independent LLM
  generation (zero-shot, few-shot, RAG and RAG few-shot prompts), namespace
  building, and a separate validation step with
  PDF reports. Generation reads no ground truth: the number of permissions per
  role is a setting (model decides, fixed, range or per role), and RAG is optional. The
  knowledge base is a list of permission entries (name and description) from
  a CSV catalogue or documentation; the prompt shows only their text.
  Validation adds match precision, recall and F1 (pairs with similarity ≥ 0.7)
  next to the alignment score. Streamlit app with generate, validate and
  knowledge-base tabs. `run_scenarios.py` generates and validates every
  strategy and count rule in one go (all 115 roles by default, `--roles N`
  for the first N).
- **Results** (`docs/results.md`): every generator scenario and every miner
  baseline on the Azure data.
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
