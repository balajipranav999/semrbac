# Evaluation

The miner, every baseline and any roles file you bring are scored by one function, `evaluate_roles()` in [semrbac/evaluate/report.py](../semrbac/evaluate/report.py). It reports the three paper metrics (coverage, Jaccard, cohesion) and a few extra checks, which are kept apart under `"extra"` in JSON.

```bash
# score any saved roles file (JSON list of permission lists)
python -m semrbac.evaluate --roles outputs/baselines/syntactic/roles.json
python -m semrbac.evaluate --roles my_roles.json --config configs/evaluate/quickstart_tfidf.json
```

`--config` picks the data files and the embedding used for cohesion: `configs/evaluate/base.json` (SBERT, default) or `quickstart_tfidf.json`; any miner config also works. `--assignment` (optional) is a JSON `{user: [role index, ...]}`; without it, a user gets every role whose permissions they all hold. Writes `evaluation.json` and `jaccard.csv` next to the roles file (or to `--out`).

## The numbers

| Number | Computed by | Definition |
|---|---|---|
| `coverage_pct` | `create_reconstructed_upa` | Share of the (user, permission) pairs in the data that the roles rebuild, when each user gets every role they fully hold |
| `jaccard_mean`, `jaccard_bands` | `perform_jaccard_mapping` | For each role, the closest real role by Jaccard (shared / all permissions); High > 0.7, Medium > 0.3, else Low |
| `cohesion_mean` | `calculate_role_cohesion` | Mean pairwise cosine similarity of each role's permission descriptions, averaged over roles; a single-permission role counts as 1.0 |
| `ground_truth_cohesion` | as in `evaluate_cohesion_comparison` | The same cohesion for the real roles |
| `extra.cohesion_mean_without_single_permission_roles` | [report.py](../semrbac/evaluate/report.py) | `cohesion_mean` leaving out single-permission roles, so many one-permission roles cannot inflate it |
| `extra.reconstruction` | [coverage.py](../semrbac/evaluate/coverage.py) | With the method's own assignment: true positives, false positives (access added), false negatives, precision, recall, reconstruction accuracy = 1 - (FP + FN) / pairs in the data |
| `extra.checks` | [checks.py](../semrbac/evaluate/checks.py) | Single-permission roles, roles nobody gets, roles only one user gets, mean role size, mean holders |

## Tricky cases

- **Coverage vs reconstruction.** Coverage uses the "fully holds" rule for every method, as in the notebooks, so it can never add access. Reconstruction uses each method's own assignment, which matters for the Boolean baseline (it adds access) and for LLM roles with `ASSIGNMENT_MIN_OVERLAP` < 1.
- **False positives and reconstruction accuracy** follow the standard Boolean-matrix-factorisation definitions above.
- **Cohesion depends on the embedding model.** Compare methods only with the same `EMBEDDING`. To measure cohesion with a second model, score the saved `roles_<strategy>.json` again with `python -m semrbac.evaluate --config` pointing at a config with another `EMBEDDING`.
