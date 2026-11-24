# configs/

One JSON file per component. Each file holds the named runs of the paper for that component. The generator keeps its settings in [semrbac/generator/config.py](../semrbac/generator/config.py).

| File | Read by | Runs | Defaults for every setting |
|---|---|---|---|
| [miner.json](miner.json) | `python -m semrbac.miner --run <name>` (and `semrbac.evaluate --run <name>`) | 9: `modified_*` and `unmodified_*` per embedding (sbert, glove, fasttext, word2vec), `modified_sbert_no_delta` | `Config` in [semrbac/miner/config.py](../semrbac/miner/config.py) |
| [baselines.json](baselines.json) | `python -m semrbac.baselines --run <name>` | 2: `llm`, `llm_with_upa` | `Config` in [semrbac/baselines/config.py](../semrbac/baselines/config.py) |
| [annotate.json](annotate.json) | `python -m semrbac.annotate --run <name>` | `azure`, `aws` | `Config` in [semrbac/annotate/config.py](../semrbac/annotate/config.py) |

## Run settings

1. The command builds the component's `Config`, which has every setting with its default.
2. It applies the settings that the run lists in the JSON file. The `about` line is only a description.
3. It checks the result: a misspelt setting name or an invalid value stops with an error.
4. The results go to `outputs/<component>/<run name>/`, with every setting used saved as `config.json`.

For example, this run in `miner.json` keeps all defaults except the metric and the embedding:

```json
"unmodified_glove": {
  "about": "Unmodified metric (baseline): picks roles by coverage only (cohesion not used). Embedding: GloVe word vectors, for comparison.",
  "METRIC": "unmodified", "EMBEDDING": "glove"
}
```

## Commands

```bash
python -m semrbac.miner --list                              # the runs, with their about lines
python -m semrbac.miner --run modified_sbert modified_glove modified_fasttext modified_word2vec
python -m semrbac.miner --run unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec
python -m semrbac.miner --run all
python -m semrbac.baselines --run llm llm_with_upa   # needs Ollama
```

To try another setting, add a run to the file, for example `"k7": {"about": "...", "NUM_CLUSTERS": 7}`, and run it with `--run k7`. File paths are relative to the repository root. Keys starting with `_` are notes and are ignored.
