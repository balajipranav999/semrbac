# Changelog

SemRBAC has been developed over roughly a year of work on semantically-aware
role-based access control. This file summarises how the project grew, from the
first experiments to the current release.

## Current release

One installable package (`pip install -e .`) bringing all parts of the project
together, with documentation, configs, tests and a demo.

- **Data**
  - `data/azure/`: Azure RBAC dataset (115 roles, 571 permissions, 1,602
    role-permission pairs, 673 users) with permission and role descriptions,
    a RAG knowledge base, a datasheet and checksums.
  - `data/aws/`: AWS dataset (managed policies, IAM actions and policy
    descriptions) with a datasheet and checksums.
  - `data/synthetic/`: an LLM-generated role catalogue from the role generator,
    with a datasheet.
- **Semantic role miner** (`semrbac/miner/`): permission embeddings (SBERT,
  GloVe, FastText, Word2Vec), K-Means split, FastMiner candidates, delta-approx
  selection, Standard and Global strategies, and evaluation. Run from the
  command line with JSON configs (`configs/miner/`), or step by step in the
  notebooks (`notebooks/`).
- **Role generator** (`semrbac/generator/`): six-stage LLM pipeline (zero-shot,
  few-shot and RAG few-shot generation, namespace building, validation and PDF
  reports), with a Streamlit app.
- **Role annotator** (`semrbac/annotate.py`): cohesion, purpose alignment,
  HIGH/MID/LOW tiers and auditor flags for an existing role catalogue.
- **Baselines** (`semrbac/baselines/`): syntactic, Boolean, LLM and
  LLM-with-UPA methods, scored the same way as the miner. LLM prompts and
  answers are saved and can be replayed without an LLM.
- **Evaluation** (`semrbac/evaluate/`): coverage, Jaccard mapping and cohesion
  for any set of roles, plus extra checks (false positives, single-permission
  roles).
- **Demo** (`demo/`): Streamlit demo that runs without an API key or model
  download.
- **Reproduction**: `scripts/reproduce_paper.sh`, `scripts/checksums.py` and a
  Colab quick start (`notebooks/quickstart.ipynb`).
- **Documentation**: a README in every folder and a guide per component in
  `docs/`.
- **Tests**: pytest suite for the miner, evaluation, annotator, baselines and
  configs.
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
