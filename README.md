# SemRBAC: Semantically Aware Role Mining and Role Generation

**Towards intelligent and semantically meaningful design of roles.** SemRBAC brings natural language processing (NLP) into Role-Based Access Control (RBAC). It reads *what each permission means*, not only *who holds it*, and uses that meaning to

- **generate** realistic role data with a language model and validate it against real roles, and
- **mine** roles whose permissions belong to one area of access.

**New here?** Read [docs/README.md](docs/README.md) first: it explains every term (UPA, sub-UPA, FastMiner, δ-Approx, cohesion, namespace, ...) and which page to read next. Every folder has its own README.

## The problem: role mining ignores meaning

Role mining looks at the user-permission table as anonymous columns. To the algorithm every domain looks the same, but the permission names carry the domain meaning:

| | P1 = `devices/create` | P2 = `supportTickets` | P3 = `bitlockerKeys` |
|---|:---:|:---:|:---:|
| **U1** | 1 | 1 | 0 |
| **U2** | 1 | 0 | 1 |

The miner only sees P1, P2, P3. Because it treats every column alike, a mined role can **mix unrelated areas**, for example *Azure support tickets + Microsoft 365 service requests + admin center read + BitLocker key read* in one role.

## The idea: meaning decides which permissions may share a role

- The **description** of each permission decides which permissions *may* share a role: Sentence-BERT turns every description into an embedding, and K-Means groups similar ones into clusters.
- The **user-permission data (UPA)** decides which combinations *become* roles: FastMiner and δ-Approx run inside each cluster.

Each mined role holds permissions of one area that users really hold together. Cross-domain mixing is not filtered out afterwards; it is impossible by construction.

## Datasets

| Dataset | What it holds |
|---|---|
| **Azure** | Built-in Microsoft Entra ID roles with their descriptions, the permissions each role grants (with descriptions), and user-role assignments. |
| **AWS** | AWS managed policies with their descriptions and the IAM actions each policy grants. |

See [data/README.md](data/README.md) and the datasheets.

## Role generation and validation

Inputs and a knowledge base feed the prompt; the language model drafts permissions for each role, which are then de-duplicated, standardised and validated.

| Stage | What happens |
|---|---|
| 1 Inputs | Roles CSV (name and description; the description is also the search query), Permissions CSV (target count and example roles; the role's own rows are held out and only used to score it), Microsoft Graph API PDF (documentation, no role data). |
| 2 Knowledge base | Built once from the PDF: PyMuPDF extracts the text, NLTK splits it into sentences, a sliding window joins them into chunks, Sentence-BERT embeds every chunk. |
| 3 Generate drafts | The role description is embedded, the closest chunks are retrieved and put into the prompt with the role name, example roles and the target count. The reply is cleaned to one permission per line. |
| 4 De-duplicate | Drafts of all roles are pooled; drafts with nearly the same meaning form a group and the shortest wording is kept. The result is the **permission namespace**. |
| 5 Standardise | Every draft is replaced by its nearest namespace entry, so roles that mean the same thing share one wording. |
| 6 Validate | Generated and real permissions of each role are compared by meaning and paired one-to-one with the Hungarian method; the results go into a PDF report. |

Three prompting strategies (`GENERATION_STRATEGY` in `semrbac/generator/config.py`):

| Strategy | Prompt holds |
|---|---|
| `few-shot` | example roles only |
| `rag` (retrieval) | the closest documentation chunks |
| `rag-few-shot` (hybrid, default) | the closest chunks + example roles |

The language model is a setting: `llama3.1:8b` through Ollama by default; OpenAI (for example GPT-4o) and Google Gemini models also work. Details: [docs/generator.md](docs/generator.md).

## Semantically aware role mining

| Stage | Input to output |
|---|---|
| 1 Prepare | UA (user to role) x PA (role to permission) gives the UPA. A user holds a permission if at least one of their roles grants it. |
| 2 Embed | Each permission description becomes a Sentence-BERT (`all-MiniLM-L6-v2`) embedding. No user data is used. |
| 3 Cluster and split | K-Means groups the embeddings; the UPA is split into one sub-UPA per cluster, so every user-permission pair lands in exactly one sub-UPA. |
| 4 FastMiner | A sub-UPA gives candidate roles: every user's permission set plus the overlap of every two sets. |
| 5 δ-Approx | Picks candidates one by one until nearly all user-permission pairs are explained. |
| 6 Evaluate | Rebuild the UPA from the roles; measure coverage and cohesion; match each mined role to its closest real role. |

**How δ-Approx picks the next role.** The *unmodified* metric takes the candidate that explains the most uncovered pairs. The SemRBAC (*modified*) metric also considers how related the candidate's permissions are, so roles whose permissions belong together are preferred.

**Standard and Global miner.** Both build candidates per cluster in the same way. The *Standard* miner runs δ-Approx inside each cluster and merges the roles; the *Global* miner pools the candidates of all clusters and runs δ-Approx once on the full UPA.

**Why Sentence-BERT.** Permission descriptions are sentences, so a sentence model fits. Word2Vec, GloVe and FastText read single words and average them, losing word order; they are kept for comparison, one config each.

| | Sentence-BERT (used) | Word2Vec, GloVe, FastText |
|---|---|---|
| Reads | the whole description | single words, then averages |
| Word order | kept | lost |
| Built for | comparing sentences | comparing single words |

**How roles are judged.**
- *Coverage:* share of the user-permission pairs in the data that the mined roles give back. A role is given to a user only if the user holds all of it, so no user gains a permission they lack.
- *Cohesion:* how related a role's permissions are (mean pairwise cosine similarity), compared with Microsoft's own roles.
- *Alignment:* each mined role is matched to its closest real role by Jaccard similarity.

**What we found.** Clustering by meaning keeps every mined role inside one area of access. The mined roles are at least as cohesive as Microsoft's human-designed roles. Without the semantic layer, permissions shared by many roles act as bridges that pull unrelated areas into the same mined role. Details: [docs/miner.md](docs/miner.md).

## Live demos

| App | What it does |
|---|---|
| <https://rbac-nlp.streamlit.app/> | RBAC-NLP app |
| <https://rbacgenerator.streamlit.app/> | LLM role generator (web UI) |

To run the demos yourself, see [demo/README.md](demo/README.md).

## What we release

| Component | Location | What it is |
|---|---|---|
| Azure RBAC dataset | [data/azure/](data/azure/) | Roles with descriptions, role-permission pairs, user-role assignments, and the RAG knowledge base. [Datasheet](data/azure/DATASHEET.md). |
| AWS RBAC dataset | [data/aws/](data/aws/) | Managed policies, IAM actions and descriptions; no users. [Datasheet](data/aws/DATASHEET.md). |
| Synthetic catalogue | [data/synthetic/](data/synthetic/) | A role catalogue made by the role generator, with its namespace, validation results and PDF report. [Datasheet](data/synthetic/DATASHEET.md). |
| Role generator | [semrbac/generator/](semrbac/generator/) | RAG knowledge base, prompting strategies, namespace, Hungarian-matching validation, PDF report, Streamlit UI. |
| Semantic role miner | [semrbac/miner/](semrbac/miner/) | Embeddings, K-Means, FastMiner, δ-Approx (modified and unmodified metric, Standard and Global miner). |
| Notebooks | [notebooks/](notebooks/) | The 10 `MM_*` / `UM_*` experiment notebooks and a Colab quick start. |
| Evaluation | [semrbac/evaluate/](semrbac/evaluate/) | Coverage, Jaccard alignment and cohesion for any set of roles. |
| Baselines | [semrbac/baselines/](semrbac/baselines/) | Role mining without meaning (syntactic), Boolean matrix factorisation, and LLM baselines, scored by the same evaluation. |
| Role annotator | [semrbac/annotate.py](semrbac/annotate.py) | Reviews an existing role catalogue (Azure, AWS or your own). For every role it measures cohesion (are the permissions about the same thing?) and purpose alignment (do they match the role description?), assigns HIGH / MID / LOW tiers, and flags roles to review: too broad, off-purpose, single-permission, missing description or unused. |
| Configs, scripts, demo | [configs/](configs/), [scripts/](scripts/), [demo/](demo/) | One JSON file per experiment, the reproduction script, data checksums, a demo app. |

## Contributions

- **Permission descriptions are a first-class input** to role mining: NLP decides which permissions may share a role, user data decides which roles exist.
- **A semantic selection metric** for δ-Approx that rewards roles whose permissions belong together.
- **An end-to-end generator and validator** that turns free-text LLM output into a shared permission vocabulary (the namespace) and scores it against real roles.
- **A documented RBAC benchmark with permission semantics** from two cloud providers, plus one evaluation for every method.

## Repository layout

```
semrbac/
├── README.md  LICENSE  LICENSE-DATA  CITATION.cff  CHANGELOG.md
├── CONTRIBUTING.md  GOVERNANCE.md  THIRD_PARTY.md
├── pyproject.toml          package and pinned dependency versions
├── data/                   README: every file and checksums explained
│   ├── azure/              role / permission / user CSVs, RAG knowledge base, datasheet, SHA256SUMS
│   ├── aws/                policy / action CSVs, datasheet, SHA256SUMS
│   └── synthetic/          saved LLM-generated catalogue, datasheet, SHA256SUMS
├── semrbac/                the Python package (README: which file does what)
│   ├── data.py             loading the CSVs, embeddings for the annotator, shared settings
│   ├── annotate.py         role annotator: cohesion, purpose alignment, tiers and review flags per role
│   ├── miner/              semantic miner and its command line
│   ├── baselines/          syntactic, Boolean, LLM, LLM-with-UPA
│   ├── evaluate/           coverage, Jaccard and cohesion for any roles, plus extra checks
│   └── generator/          LLM role generator scripts + Streamlit UI
├── configs/                README: every config explained
│   └── annotate/  miner/  baselines/  evaluate/     one JSON file per experiment
├── scripts/                README: how to use both scripts
│   ├── reproduce_paper.sh  regenerates every number in the paper
│   └── checksums.py        create / verify data checksums
├── notebooks/              README: each notebook and its config
│   ├── quickstart.ipynb    Colab quick start
│   ├── ModifiedMetrics/    MM_* notebooks (modified metric)
│   └── UnmodifiedMetrics/  UM_* notebooks (unmodified metric)
├── tests/                  pytest unit tests (no model downloads)
├── demo/                   Streamlit demo, no API key needed; hosted demo links
├── docs/                   start with docs/README.md; one page per component + analysis reports
└── legacy/                 reference copies of the project's earlier repositories (README explains)
```

The annotator, miner, baselines and evaluation work the same way: `python -m semrbac.<component> --config configs/<component>/<name>.json`. Results go to `outputs/<component>/<config name>/` (git-ignored), so a run never overwrites released files. The generator is configured in `semrbac/generator/config.py` and run with `python semrbac/generator/main.py`; it writes to `outputs/generator/`.

## Installation

Requires **Python 3.10 or newer** (tested with 3.12).

```bash
git clone https://github.com/bits-hyd-semrbac/semrbac.git
cd semrbac
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[embeddings]"            # core + SBERT / GloVe / FastText / Word2Vec
python scripts/checksums.py --verify      # confirm you have the right data version
python -m pytest                          # optional: run the unit tests
```

| Extra | Adds | Needed for |
|---|---|---|
| (none) | numpy, pandas, scipy, scikit-learn | data loading, evaluation, the offline install check |
| `embeddings` | sentence-transformers, torch, gensim | Sentence-BERT (the paper's setting) and the word-vector comparisons |
| `llm` | ollama, openai | LLM baselines |
| `generator` | `embeddings` + `llm` + google-genai, nltk, pymupdf, fpdf, matplotlib, streamlit | role generator |
| `demo` | streamlit | `demo/app.py` |
| `dev` | pytest | tests |
| `all` | all of the above | |

LLMs run locally through [Ollama](https://ollama.com) by default (`llama3.1:8b`). OpenAI and Google models are optional and read their keys from `OPENAI_API_KEY` / `GEMINI_API_KEY`. **Never commit keys to the repository.**

## Quick start

**No install:** open [notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) in Colab, or run the [demo](demo/) (`pip install -r demo/requirements.txt`, then `streamlit run demo/app.py`).

**Mine roles with Sentence-BERT**

```bash
python -m semrbac.miner --config configs/miner/modified_sbert.json      # semantic (modified) metric
python -m semrbac.miner --config configs/miner/unmodified_sbert.json    # unmodified metric
```

Writes the mined roles of the Standard and Global miner, their closest real roles, their cohesion and a summary to `outputs/miner/<config name>/`. Each notebook has a config ([notebooks/README.md](notebooks/README.md)); you can also open the notebook itself and run it top to bottom. See [docs/miner.md](docs/miner.md).

**Generate and validate role data with a language model**

```bash
ollama pull llama3.1:8b
streamlit run semrbac/generator/app.py            # web UI
python semrbac/generator/main.py                  # one run, settings in semrbac/generator/config.py
python semrbac/generator/test.py                  # several models x several runs (MODELS_TO_TEST)
python semrbac/generator/analyse_test_results.py  # mean and spread per model
```

The knowledge base is Microsoft Graph documentation, so the generator runs on Azure. To inspect a saved run without an LLM, open [data/synthetic/azure_rag-few-shot_llama3.1-8b/](data/synthetic/azure_rag-few-shot_llama3.1-8b/). See [docs/generator.md](docs/generator.md).

**Compare and score**

```bash
python -m semrbac.baselines --config configs/baselines/syntactic.json configs/baselines/boolean.json
python -m semrbac.baselines --config configs/baselines/llm_llama3.1-8b.json configs/baselines/llm_upa_llama3.1-8b.json   # needs Ollama
python -m semrbac.evaluate --roles my_roles.json --config configs/evaluate/base.json   # any roles: a JSON list of permission lists
python -m semrbac.annotate --config configs/annotate/azure.json configs/annotate/aws.json   # review an existing catalogue
```

See [docs/baselines.md](docs/baselines.md), [docs/evaluate.md](docs/evaluate.md) and [docs/annotate.md](docs/annotate.md).

**Offline install check.** The `quickstart_*` configs, the demo and the Colab notebook swap Sentence-BERT for a simple word-count vectoriser so they run in seconds without a model download (`bash scripts/reproduce_paper.sh --quick` runs them all). Use them only to check that everything works; they are not the paper's setting.

## Checking the data (checksums)

A checksum is a fingerprint of a file: the same file always gives the same 64-character code, and changing even one character changes the code completely. Each data folder has a `SHA256SUMS` file with the code of every released file. One command compares your files with that list:

```bash
python scripts/checksums.py --verify
```

`OK` for every folder means you have exactly the data the paper used. `CHANGED` or `MISSING` means a file was edited, corrupted or not fully downloaded: download it again. More, with an example, in [data/README.md](data/README.md#checksums-in-plain-words).

## Use cases

- **Role-mining researchers:** use `data/azure/` as a benchmark with permission semantics; add your miner as a baseline (see [docs/baselines.md](docs/baselines.md)) or score its output with `python -m semrbac.evaluate`.
- **Administrators and auditors:** point the annotator at your own catalogue and get the roles that look too broad or off-purpose (`flagged_roles.csv`).
- **Metric designers:** compare the unmodified and the semantic selection metric (`configs/miner/unmodified_*.json` vs `modified_*.json`), and role quality across providers (`configs/annotate/azure.json` vs `aws.json`).
- **People without real data:** use `data/synthetic/` or the generator to draft a role catalogue for a job area.

## Reproducing the paper

```bash
pip install -e ".[embeddings,dev]"
bash scripts/reproduce_paper.sh            # annotator, miner (all embeddings, both metrics), syntactic + Boolean baselines
bash scripts/reproduce_paper.sh --llm      # also LLM baselines and the generator (pip install -e ".[all]", Ollama)
```

Every miner, annotator and baseline step is a config in [configs/](configs/); the generator steps run the generator scripts. See [scripts/README.md](scripts/README.md) for what each mode runs and how long it takes.

The miner package and the notebooks share the same functions, so the command line gives the same roles as the notebook. Each of the 10 `MM_*` / `UM_*` notebooks has a config ([notebooks/README.md](notebooks/README.md) has the list).

## How to cite

Please cite the software and the dataset using [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button).

## Licence

- Code: [Apache-2.0](LICENSE)
- Data: [CC BY 4.0](LICENSE-DATA)
- Upstream sources and models keep their own terms: see [THIRD_PARTY.md](THIRD_PARTY.md).

## Maintenance and contact

See [GOVERNANCE.md](GOVERNANCE.md) for maintainers, the support window and how decisions are made. Please report problems through GitHub Issues.
