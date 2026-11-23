# Role annotator

The annotator reviews an existing role catalogue and flags the roles that deserve a closer look. Every role gets two scores:

- **Cohesion:** the degree to which the role's permissions concern the same area.
- **Purpose alignment:** the match between the permissions and the purpose stated in the role description.

Each score gets a HIGH / MID / LOW tier, and roles that look too broad, off-purpose, single-permission, undocumented or unused are flagged for review. It needs only the roles, their permissions and descriptions; user data is optional. It runs on Azure, on AWS, or on your own catalogue.

```bash
python -m semrbac.annotate                     # azure, the 115 Microsoft Entra roles
python -m semrbac.annotate --run azure aws
python -m semrbac.annotate --list              # every run, with a one-line description
python -m semrbac.annotate --permissions my_perms.csv --roles my_roles.csv --name my_org
```

## Files

| File | Contents |
|---|---|
| `scores.py` | `role_cohesion`, `purpose_alignment`, `tier_cutoffs`, `to_tier`, `flags_for`, `annotate_catalogue` (all scores for one catalogue), `summarise` |
| `config.py` | `Config` (every setting and its default), the runs from [configs/annotate.json](../../configs/annotate.json) (`RUNS`), `own_catalogue()` for a catalogue given as files |
| `__main__.py` | Command line: loads the catalogue, scores it, saves the results |
| `__init__.py` | Makes `Config`, `RUNS`, `annotate_catalogue`, `summarise`, ... importable as `from semrbac import annotate` |

It uses `semrbac/data.py` for loading and embeddings, and the miner's `compute_cohesion()` (`semrbac/miner/modified.py`) for cohesion, so cohesion is computed exactly as in the miner. Unlike the miner, it gives a role with fewer than two permissions no cohesion score (it is flagged `single-permission` instead).

## Method

1. **Load.** The permissions file gives each role's permissions and their descriptions; the optional roles file gives the role descriptions; the optional users file gives the number of holders of each role.
2. **Embed.** Permission descriptions and role descriptions are embedded in one call (Sentence-BERT by default), so they share one vector space.
3. **Score** each role: cohesion and purpose alignment (below).
4. **Tier.** Both scores get HIGH / MID / LOW.
5. **Flag.** Rules on size, tiers, description and holders give the review flags.
6. **Save.** One row per role, the flagged roles, and a catalogue summary.

## Inputs

| Setting | File | Columns |
|---|---|---|
| `PERMISSIONS_FILE` | required | `role`, `permission(action)`, `description` (one row per role-permission pair) |
| `ROLES_FILE` | optional; needed for purpose alignment | first column = role, second = role description |
| `USERS_FILE` | optional; adds holder counts and the `unused` flag | `UserPrincipalName`, `DirectoryRoles` (comma-separated) or one row per user-role pair |

## Cohesion

- **Input:** the descriptions of the role's permissions.
- **Output:** the mean cosine similarity over all pairs of permissions in the role; higher means more related.
- **Points to note:**
  - A role with **one permission has no pairs**, so it gets **no score**. It is flagged `single-permission` instead.
  - Roles with many permissions tend to score lower even when they make sense (for example `AmazonEC2FullAccess`). Read cohesion together with size.
  - Scores depend on the embedding model. Compare roles scored with the **same** model only.

## Purpose alignment

- **Input:** the role's own description, and the descriptions of its permissions.
- **Output:** the mean cosine similarity between the role description and each permission description. The output also lists the `least_aligned_permissions` (the permissions that fit the description worst), with their similarity.
- **Points to note:**
  - Short or generic role descriptions (for example "Provides full access to Amazon EC2") give low alignment even for a correct role. The score measures the text match, not the correctness of the role.
  - With TF-IDF, role and permission texts are embedded together, so they share one vocabulary.

## Tiers: HIGH / MID / LOW

Both scores get a tier (`cohesion_tier`, `alignment_tier`).

| `TIER_METHOD` | Meaning |
|---|---|
| `quantile` (default) | Relative to this catalogue: the top third of roles is HIGH, the middle third MID, the bottom third LOW (`TIER_QUANTILES`). This works with any embedding model, and the cut values used are saved in `summary.json`. |
| `fixed` | Absolute cut-offs from `COHESION_CUTOFFS` / `ALIGNMENT_CUTOFFS`. |

With `quantile`, about a third of the roles are always LOW, so a LOW tier means "worse than most roles in this catalogue", not "bad". These tiers are not the same as the High / Medium / Low **Jaccard alignment** labels the miner gives each mined role.

## Review flags

| Flag | Condition | Review action |
|---|---|---|
| `broad` | at least `BROAD_MIN_PERMISSIONS` permissions **and** LOW cohesion | Consider splitting the role into smaller, focused roles. |
| `off-purpose` | LOW purpose alignment | Check that the `least_aligned_permissions` belong in this role and that the description is current. |
| `single-permission` | exactly one permission | Confirm that a role is needed instead of a direct grant. |
| `no-description` | no role description found | Add one; alignment cannot be scored. |
| `unused` | a user file is given and nobody holds the role | Consider retiring it. |

## Runs

The released catalogues are the runs in [configs/annotate.json](../../configs/annotate.json):

| Run | Catalogue |
|---|---|
| `azure` (default) | the 115 Microsoft Entra roles, with role descriptions and holder counts from the Azure user file |
| `aws` | 20 AWS managed policies, treated as roles (`data/aws/`); no user file, so no holder counts |
| `quickstart_aws_tfidf` | install check: AWS with TF-IDF word counts, no model download |

To try another setting, add a run to `configs/annotate.json`. A misspelt setting name or an invalid value stops the run with an error.

## Outputs

```
outputs/annotate/<run name>/
├── role_scores.csv    one row per role: permissions, holders, cohesion, purpose_alignment,
│                      cohesion_tier, alignment_tier, flags, least_aligned_permissions
├── flagged_roles.csv  only the flagged roles, lowest cohesion first
├── summary.json       means, medians, tier counts, tier cut-offs, flag counts
└── config.json        every setting used
```

## Reviewing your own catalogue

1. Export your roles as a CSV with `role, permission(action), description`. Optionally add a role-description CSV and a user CSV.
2. Run `python -m semrbac.annotate --permissions my_perms.csv --roles my_roles.csv --users my_users.csv --name my_org` (`--roles` and `--users` are optional) and open `outputs/annotate/my_org/flagged_roles.csv`.

Or upload the CSV in the demo app (`streamlit run demo/app.py`).

## Settings

Defaults in the `Config` class of [config.py](config.py); each run in [configs/annotate.json](../../configs/annotate.json) changes only the settings it lists.

| Key | Default | Meaning |
|---|---|---|
| `DATASET_NAME` | `Azure` | Label used in the output |
| `PERMISSIONS_FILE`, `ROLES_FILE`, `USERS_FILE` | the Azure files; no user file | Inputs (see above) |
| `EMBEDDING_BACKEND`, `EMBEDDING_MODEL` | `sbert`, `all-MiniLM-L6-v2` | `sbert`, `gensim` or `tfidf`, and the model name |
| `TIER_METHOD` | `quantile` | `quantile` or `fixed` |
| `TIER_QUANTILES` | `[0.33, 0.67]` | Quantiles for MID and HIGH |
| `COHESION_CUTOFFS`, `ALIGNMENT_CUTOFFS` | `{"HIGH": 0.5, "MID": 0.3}` | Used only with `fixed` |
| `BROAD_MIN_PERMISSIONS` | `20` | Size at which a LOW-cohesion role counts as broad |
| `OFF_PURPOSE_EXAMPLES` | `3` | Number of least-aligned permissions listed per role |
| `OUTPUT_DIR` | `outputs/annotate` | Results go to `OUTPUT_DIR/<run name>/` |

## Dependencies

`pip install -e .` is enough for `tfidf`; Sentence-BERT needs `pip install -e ".[embeddings]"`.
