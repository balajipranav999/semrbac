# configs/

A **config** is a small JSON file that holds the settings for one experiment: which data, which embedding, how many clusters, which LLM, and so on. You pick (or copy) a config instead of editing Python code. Configs are used by the annotator, the miner, the baselines and `semrbac.evaluate`. The generator has its own settings file, `semrbac/generator/config.py` (see [docs/generator.md](../docs/generator.md)).

The paper's setting is **Sentence-BERT** (`sbert`). Files named `quickstart_*` swap it for a download-free word-count vectoriser (`tfidf`) so they run in seconds; they only check an install and are not the paper's setting.

```bash
python -m semrbac.miner --config configs/miner/modified_sbert.json
```

## How a config works

- Every setting has a default in the component's `config.py`. A config only lists what it changes.
- `"extends": "base.json"` loads another config first, then applies this one on top. So `modified_sbert.json` = `base.json` + "modified metric, SBERT".
- Keys that start with `_` are comments.
- File paths are relative to the repository root.
- The run is named after the file: `configs/miner/modified_sbert.json` writes to `outputs/miner/modified_sbert/`. Two configs never overwrite each other.
- A misspelt key is an error, not silently ignored.
- The annotator, miner and baselines save the full settings they used (`config.json`) next to their results.

To make a new experiment: copy the closest config, give it a new name, change the keys you need.

## Every config

### annotate/ - score an existing role catalogue

| Config | What it runs |
|---|---|
| `base.json` | Shared settings (SBERT, tier cut-offs, flag thresholds) |
| `azure.json` | 115 Azure roles, with user counts |
| `aws.json` | 20 AWS managed policies (no user data) |
| `quickstart_aws_tfidf.json` | Install check: AWS without a model download |

### miner/ - the semantic role miner

Keys: `USERS_FILE`, `PERMISSIONS_FILE`, `EMBEDDING` (`sbert` / `glove` / `fasttext` / `word2vec`; `tfidf` for install checks), `METRIC` (`modified` / `modified_no_delta` / `unmodified`), `NUM_CLUSTERS`, `DELTA`, `STRATEGIES`, `OUTPUT_DIR`. Alpha (0.5), the K-means seed (42) and the Jaccard bands are fixed in the miner.

| Config | What it runs | Notebook |
|---|---|---|
| `base.json` | Shared settings: Azure data, K = 5, DELTA = 0.1, standard + global | |
| `modified_sbert.json` | Modified metric, SBERT | `MM_sbert.ipynb`, `MM_sbert_hierarchy.ipynb` |
| `modified_glove.json` | Modified metric, GloVe | `MM_glove.ipynb` |
| `modified_fasttext.json` | Modified metric, FastText | `MM_fasttext.ipynb` |
| `modified_word2vec.json` | Modified metric, Word2Vec | `MM_word2vec.ipynb` |
| `modified_sbert_no_delta.json` | Modified metric, SBERT, no coverage target | `MM_sbert_experiments.ipynb` |
| `unmodified_sbert.json` | Unmodified metric, SBERT | `UM_sbert.ipynb` |
| `unmodified_glove.json` | Unmodified metric, GloVe | `UM_glove.ipynb` |
| `unmodified_fasttext.json` | Unmodified metric, FastText | `UM_fasttext.ipynb` |
| `unmodified_word2vec.json` | Unmodified metric, Word2Vec | `UM_word2vec.ipynb` |
| `quickstart_tfidf.json` | Install check: modified metric without a model download | |

Every miner notebook has a config; a test checks this. The notebooks themselves are in [notebooks/](../notebooks/).

### baselines/ - methods we compare against

| Config | What it runs | Needs |
|---|---|---|
| `base.json` | Shared settings, same data and scoring as the miner (`EMBEDDING` for cohesion) | |
| `syntactic.json` | Classic role mining on the whole UPA, coverage only (`delta_approx_rmp` with the unmodified metric) | nothing |
| `boolean.json` | Boolean matrix factorisation | nothing |
| `llm_llama3.1-8b.json` | LLM groups permissions from their descriptions | Ollama |
| `llm_upa_llama3.1-8b.json` | Same, and the prompt also shows who holds what | Ollama |
| `llm_gpt-4o-mini.json`, `llm_upa_gpt-4o-mini.json` | The two LLM baselines with OpenAI | `OPENAI_API_KEY` |
| `quickstart_syntactic_tfidf.json`, `quickstart_boolean_tfidf.json` | Install check: syntactic and Boolean without a model download | nothing |

### evaluate/ - score any roles file

| Config | What it runs |
|---|---|
| `base.json` | Azure data, cohesion with SBERT (same as the miner and baselines) |
| `quickstart_tfidf.json` | Install check: cohesion without a model download |

`python -m semrbac.evaluate --roles my_roles.json --config configs/evaluate/base.json`. Any file in `miner/` also works here.

## Never put API keys in a config

Keys are read from environment variables (`OPENAI_API_KEY`, `GEMINI_API_KEY`). A test fails if a config contains anything that looks like a key.
