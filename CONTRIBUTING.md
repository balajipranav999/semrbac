# Contributing to SemRBAC

Thanks for helping! A few simple rules keep everyone credited and the released
numbers reproducible.

## Getting set up

```bash
git clone https://github.com/bits-hyd-semrbac/semrbac.git
cd semrbac
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[all]"                              # exact versions from pyproject.toml
pip install nbstripout && nbstripout --install      # keeps notebook outputs out of git
python -m pytest                                    # all tests should pass before you open a PR
```

## Where things go

| What | Where |
|---|---|
| Loading CSVs for the annotator, embeddings for the annotator, JSON settings | `semrbac/data.py` |
| Role-quality scores (cohesion, alignment, tiers, flags) | `semrbac/annotate.py` |
| The semantic miner | `semrbac/miner/`; its functions are shared with the `MM_*` / `UM_*` notebooks (a test checks that they match), so change both together |
| A method to compare against | a new file in `semrbac/baselines/`, plus a `configs/baselines/*.json` |
| An evaluation check | `semrbac/evaluate/`, and call it from `report.py` under `"extra"` so every method gets it |
| The LLM role generator | `semrbac/generator/` |
| Experiments | one JSON file per result under `configs/`; use `"extends": "base.json"` and set only what differs; list it in `configs/README.md` |
| Reference copies | `legacy/` is read-only |

- Start every file with a short header saying what it does.
- Every setting lives in a `Config` class with a default; do not hard-code parameters in scripts.
- Code goes in Python modules. `notebooks/quickstart.ipynb` only calls the package.
- Add a test in `tests/` for new logic. Tests must not download models or call an LLM; use the `tfidf` back-end, small hand-made vectors, or `REPLAY_DIR` for LLM answers.
- If you add a step to the paper, add it to `scripts/reproduce_paper.sh`.

## Ground rules

1. **Never commit secrets.** API keys go in environment variables (`OPENAI_API_KEY`, `GEMINI_API_KEY`), never in code, notebooks or config files. `.env` files are git-ignored.
2. **No personal paths.** Use paths relative to the repository (see `REPO_ROOT` in `semrbac/data.py`), not `C:\Users\...` or `/content/drive/...`.
3. **Do not edit released data in place.** Files under `data/` are versioned and checksummed. If they must change, open an issue first, then update `SHA256SUMS` (`python scripts/checksums.py --write`) and add a `CHANGELOG.md` entry.
4. **Seed everything random** in your code (sampling, LLM calls), and write each run's outputs to its own folder named after its settings.
5. **Credit co-authors.** When committing someone else's code, add a trailer:
   `Co-authored-by: Name <email@example.com>`

## Pull requests

- Keep each PR focused on one change.
- Describe what changed and how you checked it.
- For new datasets, read the data acceptance policy in [GOVERNANCE.md](GOVERNANCE.md) first.

By contributing, you agree that your code is licensed under Apache-2.0 and your data contributions under CC BY 4.0.
