# scripts/

| Script | What it does | Run it |
|---|---|---|
| `checksums.py` | Checks that the data files are exactly the released ones | `python scripts/checksums.py --verify` |
| `reproduce_paper.sh` | Runs every experiment in the paper, one after another | `bash scripts/reproduce_paper.sh` |

## checksums.py

Every data folder has a `SHA256SUMS` file: a list of fingerprints, one per file. This script recomputes the fingerprints of the files you have and compares them with the list.

```bash
python scripts/checksums.py --verify    # check (the default; changes nothing)
python scripts/checksums.py --write     # maintainers only: record new fingerprints after an intended data change
```

`OK` for every folder means you have exactly the data the paper used. Anything else (`CHANGED`, `MISSING`) means a file differs: download it again. The full explanation, with an example, is in [data/README.md](../data/README.md#checksums-in-plain-words).

## reproduce_paper.sh

| Command | Runs | Needs | Time |
|---|---|---|---|
| `bash scripts/reproduce_paper.sh --quick` | install check: checksums, tests, annotator, miner and the two non-LLM baselines with a download-free vectoriser instead of Sentence-BERT | `pip install -e ".[dev]"` | about a minute |
| `bash scripts/reproduce_paper.sh` | checksums, tests, annotator on Azure and AWS, miner with all 8 modified / unmodified configs, the no-coverage-target run (`MM_sbert_experiments`), syntactic and Boolean baselines | `pip install -e ".[embeddings,dev]"` | tens of minutes; downloads about 3 GB of word vectors once |
| `bash scripts/reproduce_paper.sh --llm` | all of the above, plus the LLM baselines and the generator scripts (`main.py`, then `test.py` over `MODELS_TO_TEST` and `analyse_test_results.py`) | `pip install -e ".[all]"`, Ollama with `llama3.1:8b`; `OPENAI_API_KEY` / `GEMINI_API_KEY` for the GPT / Gemini models in `test.py` | hours |

Results go to `outputs/` (one folder per config; the generator writes to `outputs/generator/`). On Windows, run it from Git Bash or WSL, or run the commands in the script one by one.
