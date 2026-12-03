# Contributing to SemRBAC

Thanks for helping! A few simple rules keep everyone credited and the released
numbers reproducible.

## Getting set up

```bash
git clone https://github.com/balajipranav999/semrbac.git
cd semrbac
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[all]"                              # exact versions from pyproject.toml
python -m pytest                                    # all tests should pass before you open a PR
```

## Repository layout

| Item | Location |
|---|---|
| Helpers shared by miner, baselines, evaluation and annotator (CSV loading, embeddings for the annotator, the settings base class) | `semrbac/shared.py` |
| Role annotator (cohesion, purpose alignment, tiers, review flags) | `semrbac/annotate/` |
| The semantic miner and its three metrics | `semrbac/miner/`: `modified.py`, `modified_no_delta.py` and `unmodified.py` match the original `MM_*` and `UM_*` notebooks in `legacy/` (a test checks this) |
| The LLM baselines | `semrbac/baselines/` |
| A new selection metric | a new module in `semrbac/miner/`, an entry in `METRICS` in `semrbac/miner/__init__.py`, plus a run in `configs/miner.json` |
| An evaluation check | `semrbac/evaluate/`, and call it from `report.py` under `"extra"` so every method gets it |
| The RBAC Role Permission Generator | `semrbac/generator/` |
| Experiments | one run per result in the component's file in `configs/` (`miner.json`, `baselines.json`, `annotate.json`): a name, a one-line `about`, and the settings that differ from the defaults in the `Config` class |
| Documentation | the `README.md` of the folder you change |
| Reference copies | `legacy/` is read-only |

- Start every file with a short header describing its purpose.
- Every setting lives in a `Config` class with a default; do not hard-code parameters in scripts.
- Code goes in Python modules.
- Add a test in `tests/` for new logic. Tests must not download models or call an LLM; use the `tfidf` back-end, small hand-made vectors, or a saved run with `--saved-answers` for LLM answers.
- If you add an experiment, add its command to the *Reproducing the results* section of `README.md`.

## Ground rules

1. **Never commit secrets.** API keys go in environment variables (`OPENAI_API_KEY`, `GEMINI_API_KEY`), never in code, notebooks or config files. `.env` files are git-ignored.
2. **No personal paths.** Use paths relative to the repository (see `REPO_ROOT` in `semrbac/shared.py`), not `C:\Users\...` or `/content/drive/...`.
3. **Do not edit released data in place.** Files under `data/` are versioned and checksummed. If they must change, open an issue first, then update `SHA256SUMS` and add a `CHANGELOG.md` entry.
4. **Seed everything random** in your code (sampling, LLM calls), and write each run's outputs to its own folder named after its settings.
5. **Credit co-authors.** When committing someone else's code, add a trailer:
   `Co-authored-by: Name <email@example.com>`

## Pull requests

- Keep each PR focused on one change.
- Describe the change and the checks you ran.
- For new datasets, read the data acceptance policy in [GOVERNANCE.md](GOVERNANCE.md) first.

By contributing, you agree that your code is licensed under Apache-2.0 and your data contributions under CC BY 4.0.
