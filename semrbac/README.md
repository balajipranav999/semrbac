# semrbac/ (the Python package)

| Part | How to run | Files | Explained in |
|---|---|---|---|
| shared | | `data.py`: reads the CSVs for the annotator and baselines, turns descriptions into vectors for the annotator, reads JSON configs | |
| annotate | `python -m semrbac.annotate --config ...` | `annotate.py`: reviews an existing role catalogue; cohesion and purpose alignment per role, HIGH / MID / LOW tiers and review flags | [docs/annotate.md](../docs/annotate.md) |
| miner | `python -m semrbac.miner --config ...` | `common.py`, `modified.py`, `modified_no_delta.py`, `unmodified.py` (mining and evaluation functions, shared with the notebooks), `embeddings/` (SBERT, GloVe, FastText, Word2Vec, TF-IDF), `__main__.py`, `config.py` | [docs/miner.md](../docs/miner.md) |
| baselines | `python -m semrbac.baselines --config ...` | `syntactic.py` (coverage-only `delta_approx_rmp`), `boolean.py`, `llm.py`, `llm_upa.py`, `config.py` | [docs/baselines.md](../docs/baselines.md) |
| evaluate | `python -m semrbac.evaluate --roles ...` | `report.py` (coverage, Jaccard and cohesion), `coverage.py` and `checks.py` (extra checks) | [docs/evaluate.md](../docs/evaluate.md) |
| generator | `python semrbac/generator/main.py`, `test.py`, `analyse_test_results.py`; `streamlit run semrbac/generator/app.py` | LLM role generator scripts | [docs/generator.md](../docs/generator.md) |

In the annotator, miner and baselines, `__main__.py` is the command line and `config.py` holds every setting with its default. A file in `configs/` changes only what it lists.

The miner, the baselines and `python -m semrbac.evaluate` all score roles with the same function (`evaluate/report.py: evaluate_roles`), so their numbers can be compared directly.
