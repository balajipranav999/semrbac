# Evaluation

The miner, the baselines and any roles file you bring are all scored by one function, `evaluate_roles()` in [report.py](report.py). Every set of roles is compared with the same **ground truth**: Azure's own 115 built-in roles, the `Role` column of `data/azure/Azure_Permission_Assignment.csv`.

```bash
# score any saved roles file (a JSON list of permission lists)
python -m semrbac.evaluate --roles outputs/miner/modified_sbert/roles_standard.json
python -m semrbac.evaluate --roles my_roles.json --run modified_glove   # score cohesion with GloVe
```

`--run` takes any miner run name (see `python -m semrbac.miner --list`): its data files are used, and its `EMBEDDING` scores cohesion. The default is `modified_sbert`.

The command writes `evaluation.json` and `jaccard.csv` next to the roles file, or to `--out`.

## The numbers

| Number | Computed by | Definition |
|---|---|---|
| `coverage_pct` | `create_reconstructed_upa` | The share of the (user, permission) pairs in the data that the roles rebuild. Each user gets only the roles whose permissions they all already hold. |
| `jaccard_mean`, `jaccard_bands` | `perform_jaccard_mapping` | For each role, the closest ground-truth role by Jaccard (shared permissions / all permissions). High > 0.7, Medium > 0.3, otherwise Low. |
| `cohesion_mean` | `calculate_role_cohesion` | The mean pairwise cosine similarity of a role's permission descriptions, averaged over roles. A single-permission role counts as 1.0. |
| `ground_truth_cohesion` | as in `evaluate_cohesion_comparison` | The same cohesion, for the ground-truth roles. |
| `extra.cohesion_mean_without_single_permission_roles` | [report.py](report.py) | `cohesion_mean` without single-permission roles, so that many one-permission roles cannot inflate it. |
| `extra.checks` | [checks.py](checks.py) | Single-permission roles, roles nobody holds, roles only one user holds, mean role size and mean holders. |

Scored against itself, the ground truth gets 100% coverage and a Jaccard of 1.0; its cohesion depends on the embedding (see [docs/results.md](../../docs/results.md)).

**Cohesion depends on the embedding model.** Compare methods only when they use the same `EMBEDDING`. To score cohesion with another model, run `python -m semrbac.evaluate` again on the saved roles with a config that uses that `EMBEDDING`.
