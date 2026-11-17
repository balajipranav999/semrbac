# Role annotator

The annotator reviews an existing role catalogue and tells you which roles deserve a closer look. For every role it answers two questions:

- **Cohesion:** are the role's permissions about the same thing?
- **Purpose alignment:** do the permissions match what the role description says the role is for?

Each answer gets a HIGH / MID / LOW tier, and roles that look too broad, off-purpose, single-permission, undocumented or unused are flagged for review. It needs only the roles, their permissions and descriptions; user data is optional. It runs on Azure, on AWS, or on your own catalogue.

```bash
python -m semrbac.annotate --config configs/annotate/aws.json
```

## Code

Everything is in one file, [semrbac/annotate.py](../semrbac/annotate.py): the `Config` class with every setting and its default, the scores, tiers and flags described below, and the command line.

The annotator uses `semrbac/data.py` for loading and embeddings, and the miner's `compute_cohesion()` (`semrbac/miner/modified.py`) for cohesion, so cohesion is computed exactly as in the miner. Unlike the miner, it gives a role with fewer than two scored permissions no cohesion score (it is flagged `single-permission` instead).

## Inputs

| Setting | File | Columns |
|---|---|---|
| `PERMISSIONS_FILE` | required | `role`, `permission(action)`, `description` (one row per role-permission pair) |
| `ROLES_FILE` | optional; needed for purpose alignment | first column = role, second = role description |
| `USERS_FILE` | optional; adds holder counts and the `unused` flag | `UserPrincipalName`, `DirectoryRoles` (comma-separated) or one row per user-role pair |

## Scores

### Cohesion: are the role's permissions about the same thing?

- **Input:** the descriptions of the role's permissions.
- **Output:** the mean cosine similarity over all pairs of permissions in the role, between -1 and 1. In practice it is 0 to 1; higher means more related.
- **Tricky cases:**
  - A role with **one permission has no pairs**, so it gets **no score** (empty), not 1.0. It is flagged `single-permission` instead.
  - Roles with many permissions tend to score lower even when they make sense (for example `AmazonEC2FullAccess`, with 1,145 actions). Read cohesion together with size.
  - Scores depend on the embedding model. Compare roles scored with the **same** model only.

### Purpose alignment: do the permissions match what the role says it is for?

- **Input:** the role's own description, and the descriptions of its permissions.
- **Output:** the mean cosine similarity between the role description and each permission description. The file also lists the `least_aligned_permissions` (the permissions that fit the description worst), with their similarity.
- **Tricky cases:**
  - Short or generic role descriptions (for example "Provides full access to Amazon EC2") give low alignment even for a correct role. The score measures how well the text matches, not whether the role is correct.
  - With TF-IDF, role and permission texts are embedded together, so they share one vocabulary.

## Tiers: HIGH / MID / LOW

Both scores get a tier (`cohesion_tier`, `alignment_tier`).

| `TIER_METHOD` | Meaning |
|---|---|
| `quantile` (default) | Relative to this catalogue: the top third of roles is HIGH, the middle third MID, the bottom third LOW (`TIER_QUANTILES: [0.33, 0.67]`). This works with any embedding model, and the cut values used are saved in `summary.json`. |
| `fixed` | Absolute cut-offs from `COHESION_CUTOFFS` / `ALIGNMENT_CUTOFFS`, for example `{"HIGH": 0.5, "MID": 0.3}`: a score ≥ 0.5 is HIGH, ≥ 0.3 is MID, anything lower is LOW. |

`quantile` is the default, because it works with any embedding model. Note that `quantile` always puts about a third of roles in LOW, so a LOW tier means "worse than most roles in this catalogue", not "bad".

These tiers are not the same as the High / Medium / Low **Jaccard alignment** labels the miner gives each mined role (Jaccard > 0.7 / > 0.3 against the closest real role).

## Flags (for auditors)

| Flag | When | What to check |
|---|---|---|
| `broad` | at least `BROAD_MIN_PERMISSIONS` (default 20) permissions **and** LOW cohesion | Could this role be split into smaller, focused roles? |
| `off-purpose` | LOW purpose alignment | Do the `least_aligned_permissions` belong in this role? Is the description out of date? |
| `single-permission` | exactly one permission | Is a role needed, or is this a direct grant? |
| `no-description` | no role description found | Add one; alignment cannot be scored. |
| `unused` | a user file is given and nobody holds the role | Can it be retired? |

## Outputs

```
outputs/annotate/<config name>/
├── role_scores.csv    one row per role: permissions, holders, cohesion, purpose_alignment,
│                      cohesion_tier, alignment_tier, flags, least_aligned_permissions
├── flagged_roles.csv  only the flagged roles, lowest cohesion first
├── summary.json       means, medians, tier counts, tier cut-offs, flag counts
└── config.json        every setting used
```

## Auditing your own catalogue

1. Export your roles as a CSV with `role, permission(action), description`. Optionally add a role-description CSV, and a user CSV.
2. Copy `configs/annotate/aws.json` to `configs/annotate/my_org.json` and change `DATASET_NAME`, `PERMISSIONS_FILE`, `ROLES_FILE` and `USERS_FILE`.
3. Run `python -m semrbac.annotate --config configs/annotate/my_org.json` and open `flagged_roles.csv`.

Or upload the CSV in the demo app (`streamlit run demo/app.py`, tab 1).

## Settings

| Key | Default | Meaning |
|---|---|---|
| `DATASET_NAME` | `Azure` | Label used in the output |
| `PERMISSIONS_FILE`, `ROLES_FILE`, `USERS_FILE` | Azure files, no users | Inputs (see above) |
| `EMBEDDING_BACKEND`, `EMBEDDING_MODEL` | `sbert`, `all-MiniLM-L6-v2` | `sbert`, `gensim` or `tfidf` |
| `TIER_METHOD` | `quantile` | `quantile` or `fixed` |
| `TIER_QUANTILES` | `[0.33, 0.67]` | Quantiles for MID and HIGH |
| `COHESION_CUTOFFS`, `ALIGNMENT_CUTOFFS` | `{"HIGH": 0.5, "MID": 0.3}` | Used only with `fixed` |
| `BROAD_MIN_PERMISSIONS` | `20` | Size at which a LOW-cohesion role counts as broad |
| `OFF_PURPOSE_EXAMPLES` | `3` | How many least-aligned permissions to list per role |
