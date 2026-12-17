# SemRBAC: Semantically Aware Role Mining and Role Generation

SemRBAC brings natural language processing into Role-Based Access Control (RBAC). It uses the *meaning* of each permission, not only its holders, to **mine** roles whose permissions belong to one area of access and to **generate** role data with a language model.

## Installation

Requirements:

- Python 3.10 or newer (tested with 3.12) and Git.
- For the RBAC Role Permission Generator and the LLM baselines only: [Ollama](https://ollama.com) (free, runs on your machine), or an OpenAI / Gemini API key.
- Disk: about 3 GB for the Python packages, 5 GB for `llama3.1:8b`. The Sentence-BERT model (about 90 MB) downloads on first use.

```bash
git clone https://github.com/balajipranav999/semrbac.git
cd semrbac
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[all]"
python -m pytest                     # unit tests and data checksums
```

On Windows PowerShell, if activation is blocked, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once. All commands run from the repository root, with the environment active.

`all` installs everything. To install less, replace `all` with the options for the parts you use, for example `pip install -e ".[embeddings,dev]"` for the miner and the tests. Every version is pinned, so each install gets the environment the tests were run with.

| Install command | Adds | Enables |
|---|---|---|
| `pip install -e .` | numpy, pandas, scipy, scikit-learn | Data loading and evaluation (`semrbac.evaluate`). |
| `pip install -e ".[embeddings]"` | sentence-transformers, torch (CPU), gensim | The miner, the unmodified-metric baseline and the annotator with Sentence-BERT (the paper's setting), GloVe, FastText or Word2Vec. |
| `pip install -e ".[llm]"` | ollama, openai | The LLM baselines (`semrbac.baselines --run llm llm_with_upa`). |
| `pip install -e ".[generator]"` | `embeddings` and `llm`, plus google-genai, streamlit, pymupdf, fpdf, nltk, matplotlib | The RBAC Role Permission Generator, its web UI (with optional synthetic users), PDF knowledge bases and PDF reports. |
| `pip install -e ".[demo]"` | streamlit | The demo app (`demo/app.py`). |
| `pip install -e ".[dev]"` | pytest | The tests and the data checksum check. |
| `pip install -e ".[all]"` | all of the above | Everything in this repository. |

### Language model (RBAC Role Permission Generator and LLM baselines only)

```bash
ollama pull llama3.1:8b     # once, about 5 GB
ollama serve                # starts Ollama; the Ollama desktop app does the same
```

To use a hosted model instead, set `OPENAI_API_KEY` or `GEMINI_API_KEY` before starting (`export OPENAI_API_KEY=...` on macOS/Linux, `$env:OPENAI_API_KEY="..."` in PowerShell) and pick the model in the web UI or in `LLM_MODEL_NAME` in [semrbac/generator/config.py](semrbac/generator/config.py). Never commit keys.

## Quick start

```bash
# RBAC Role Permission Generator: web UI
streamlit run semrbac/generator/app.py

# Semantic role miner (the paper's setting: modified metric, Sentence-BERT)
python -m semrbac.miner

# Miner with the unmodified (coverage-only) metric, the miner's own baseline
python -m semrbac.miner --run unmodified_sbert

# Baselines: LLM and LLM-with-UPA (needs Ollama)
python -m semrbac.baselines --run llm llm_with_upa

# Evaluate any set of roles
python -m semrbac.evaluate --roles my_roles.json

# Review an existing role catalogue (Azure; --run aws for AWS)
python -m semrbac.annotate
```

Results go to `outputs/<component>/`. New to the web UI? Follow the [step-by-step guide](docs/generator_ui_guide.md) or watch the [5-minute walkthrough video](docs/videos/generator_walkthrough.mp4).

## Commands

| Task | Command | Results in |
|---|---|---|
| Demo app (no LLM, no key) | `streamlit run demo/app.py` | browser, <http://localhost:8501> |
| RBAC Role Permission Generator (permissions of given roles), web UI (optional synthetic users) | `streamlit run semrbac/generator/app.py` | browser; files in `outputs/generator/app/` |
| RBAC Role Permission Generator, then PA validation, then UA generator | `python semrbac/generator/main.py` | `outputs/generator/` |
| UA generator: give synthetic users the generated roles (UA, UPA) | `python semrbac/generator/main.py assign [--users 671 --method cluster\|llm\|random]` | `outputs/generator/assignment/` |
| Every UA scenario (role map x UA method) | `python semrbac/generator/run_ua_scenarios.py --scenarios outputs/generator/scenarios` | `outputs/generator/scenarios_ua/`, plus `summary.md` |
| RBAC Role Permission Generator only (reads no ground truth) | `python semrbac/generator/main.py generate` | `outputs/generator/` |
| PA validation of saved roles, or your own role map | `python semrbac/generator/main.py validate [--generated my_roles.json]` | `outputs/generator/` (JSON and PDF report) |
| Rebuild the knowledge base | `python semrbac/generator/main.py build-kb` | `data/azure/knowledge_base/` |
| Refresh the Entra action catalogue | `az login`, then `python semrbac/generator/fetch_entra_actions.py`, then `build-kb` | `data/azure/knowledge_base/entra_resource_actions.csv` |
| Every PA scenario (strategy x count rule) | `python semrbac/generator/run_scenarios.py --only rag-few-shot__range --out outputs/generator/scenarios` | one folder per scenario, plus `summary.md` |
| Semantic role miner, modified metric (any embedding: `sbert`, `glove`, `fasttext`, `word2vec`) | `python -m semrbac.miner --run modified_sbert` | `outputs/miner/modified_sbert/` |
| Semantic role miner, no coverage target | `python -m semrbac.miner --run modified_sbert_no_delta` | `outputs/miner/modified_sbert_no_delta/` |
| Semantic role miner, unmodified metric (any embedding) | `python -m semrbac.miner --run unmodified_sbert` | `outputs/miner/unmodified_sbert/` |
| Baselines: LLM, LLM with UPA | `python -m semrbac.baselines --run llm llm_with_upa` | `outputs/baselines/llm/`, `outputs/baselines/llm_with_upa/` |
| LLM baseline, from saved answers | `python -m semrbac.baselines --run llm --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm` | `outputs/baselines/llm_saved_answers/` |
| Evaluate any roles | `python -m semrbac.evaluate --roles outputs/miner/modified_sbert/roles_standard.json` | next to the roles file (or `--out`) |
| Review a role catalogue | `python -m semrbac.annotate --run azure` | `outputs/annotate/azure/` |
| Tests | `python -m pytest` | terminal |

`--run` takes several run names, run one after the other, or `all`; `--list` prints the runs with a one-line description. `run_scenarios.py` runs all 115 Azure roles; without `--only` it runs every PA scenario (about 18 hours on a CPU with `llama3.1:8b`) and resumes if stopped. On a CPU, expect about 30 seconds per role per scenario.

## Settings and inputs

- **Generator settings** (model, strategy, permissions per role, RAG top-k, match threshold, input files): [semrbac/generator/config.py](semrbac/generator/config.py), or the sidebar of the web UI.
- **Miner, baselines, annotator**: one JSON file each in [configs/](configs/README.md) (`miner.json`, `baselines.json`, `annotate.json`) holds the named runs of the paper: each run has a one-line `about` and only the settings it changes. Every setting and its default is in the component's `Config` class ([semrbac/miner/config.py](semrbac/miner/config.py), [semrbac/baselines/config.py](semrbac/baselines/config.py), [semrbac/annotate/config.py](semrbac/annotate/config.py)). To try another setting, add a run to the JSON file; a misspelt setting name stops the run. Each run saves every setting it used as `config.json` next to its results.
- **Your own data**: CSV formats are in [data/README.md](data/README.md) and in the generator's [Inputs](semrbac/generator/README.md#inputs) section. The annotator also takes files directly: `python -m semrbac.annotate --permissions my_perms.csv --roles my_roles.csv --name mycloud`.

## Repository contents

| Component | Purpose | Guide |
|---|---|---|
| RBAC Role Permission Generator | Synthetic RBAC data. The **RBAC Role Permission Generator** (PA, role-permission assignment): a language model writes the permissions of each role from its description, with one shared wording per permission, validated against real roles. Optional add-on, the **UA generator** (user-role assignment): synthetic users are given the roles (by role groups, the language model, or at random), which gives their permissions (UPA); compared with the Azure user-role assignment data. | [semrbac/generator/](semrbac/generator/README.md) |
| Semantic role miner | From a UPA with permission descriptions: groups permissions by meaning, then mines roles inside each group (FastMiner, greedy δ-Approx) = PA; each user gets every role whose permissions they all hold = UA. Three selection metrics: modified (proposed), modified without a coverage target, and unmodified (coverage-only baseline); four embeddings: Sentence-BERT, GloVe, FastText, Word2Vec. Scored by coverage, Jaccard overlap with the real roles, and cohesion. | [semrbac/miner/](semrbac/miner/README.md) |
| Baselines | LLM and LLM-with-UPA role design. All methods are scored against the ground truth, Azure's own roles. | [semrbac/baselines/](semrbac/baselines/README.md) |
| Evaluation | Coverage, alignment and cohesion for any set of roles. | [semrbac/evaluate/](semrbac/evaluate/README.md) |
| Role annotator | Flags roles in an existing catalogue that are too broad or off-purpose. | [semrbac/annotate/](semrbac/annotate/README.md) |
| Data | Azure and AWS role data with permission descriptions, and the saved LLM outputs behind the reported numbers. | [data/](data/README.md) |
| Configs, demo, original code | The named runs of the paper (one JSON file per component), a demo app, and the original notebooks. | [configs/](configs/README.md), [demo/](demo/README.md), [legacy/](legacy/README.md) |

Terms (UPA, δ-Approx, cohesion, namespace, ...) are explained in [semrbac/README.md](semrbac/README.md).

```
semrbac/
├── shared.py          helpers shared by miner, baselines, evaluate, annotate: settings base class, run loading, CSV readers, text embeddings
├── miner/             semantic role miner: modified.py, modified_no_delta.py, unmodified.py (the three metrics),
│                      embeddings/ (sbert, glove, fasttext, word2vec), config.py, command line
├── baselines/         llm.py: LLM and LLM-with-UPA baselines
├── evaluate/          coverage, Jaccard mapping to the ground truth, cohesion (any set of roles)
├── annotate/          role annotator (scores.py, config.py, command line)
└── generator/         RBAC Role Permission Generator (scripts, run from the repository root)
    ├── main.py                 command line: generate (PA), validate (PA), assign (UA), build-kb
    ├── app.py                  web UI
    ├── config.py               all generator settings
    ├── knowledge_base_builder.py   PDF or CSV catalogue -> entries + embeddings
    ├── llm_generator.py        prompts (zero-shot, few-shot, RAG) and LLM calls
    ├── pipeline_generation.py  RBAC Role Permission Generator: drafts -> shared namespace -> role map
    ├── pipeline_validation.py  PA validation: matching against the real roles, metrics
    ├── pipeline_assignment.py  UA generator (UA, UPA), comparison with the Azure UA data
    ├── report_generator.py     PDF report
    ├── run_scenarios.py        every PA scenario in one run
    └── run_ua_scenarios.py     every UA scenario in one run
configs/    named runs: miner.json, baselines.json, annotate.json
data/       Azure, AWS and generated data, with datasheets and checksums
tests/      pytest suite
outputs/    everything the commands write (not in git)
```

## Live demos

- <https://rbac-nlp.streamlit.app/>: RBAC-NLP app
- <https://rbacgenerator.streamlit.app/>: RBAC Role Permission Generator

## Reproducing the results

```bash
pip install -e ".[all]"
python -m pytest

python -m semrbac.annotate --run azure aws
python -m semrbac.miner --run \
    modified_sbert modified_glove modified_fasttext modified_word2vec \
    unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec \
    modified_sbert_no_delta
python -m semrbac.baselines --run llm llm_with_upa   # needs Ollama
python semrbac/generator/run_scenarios.py --out outputs/generator/scenarios      # PA scenarios, all 115 roles
python semrbac/generator/run_ua_scenarios.py --scenarios outputs/generator/scenarios   # UA scenarios, 671 users
# The LLM baselines scored from their saved answers (no Ollama needed):
python -m semrbac.baselines --run llm \
    --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm
python -m semrbac.baselines --run llm_with_upa \
    --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm_with_upa
```

Set `PYTHONHASHSEED=0` before the miner runs to get the same roles every time.

## Results

All results (role mining with each embedding, the baselines, and role generation on Azure and AWS), with a plain definition of every measure, are in [docs/results.md](docs/results.md).

## Guidance

- **Ollama**: start the Ollama app or `ollama serve` before the RBAC Role Permission Generator or the LLM baselines.
- **Offline use**: run once online so the Sentence-BERT model is cached, then set `HF_HUB_OFFLINE=1`.
- **Faster generation**: use `--roles 5` for a quick try, a smaller Ollama model, or a hosted model.
- **Original data files**: `git checkout -- data/` restores the released data, so the checksum test matches again.

## Cite, licence, contact

- Cite: [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button). Cite the tagged release you used (for example `v1.0.0`, listed under [Releases](https://github.com/balajipranav999/semrbac/releases)); every release is archived with its own DOI.
- Licence: code [Apache-2.0](LICENSE), data [CC BY 4.0](LICENSE-DATA); upstream sources keep their terms ([THIRD_PARTY.md](THIRD_PARTY.md)).
- Maintenance: [GOVERNANCE.md](GOVERNANCE.md). Questions and suggestions through GitHub Issues.
