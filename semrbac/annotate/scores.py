"""
scores.py  -  the annotator's scores, tiers and flags for one role catalogue.

  role_cohesion        mean pairwise cosine similarity of a role's permission
                       descriptions (the miner's compute_cohesion(); None for a
                       role with fewer than two permissions)
  purpose_alignment    mean cosine similarity between the role description and
                       each permission description, plus the least-aligned ones
  tier_cutoffs/to_tier HIGH / MID / LOW
  flags_for            single-permission, broad, off-purpose, no-description, unused
  annotate_catalogue   all of the above, one row per role
  summarise            catalogue-level numbers for summary.json
"""

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from semrbac.shared import embed_texts
from semrbac.miner.modified import compute_cohesion

TIERS = ("HIGH", "MID", "LOW")


def role_cohesion(perms, perm_vecs) -> Optional[float]:
    """The miner's compute_cohesion(), but None for roles with fewer than two scored permissions."""
    known = [p for p in perms if p in perm_vecs]
    return compute_cohesion(frozenset(known), perm_vecs) if len(known) > 1 else None


def purpose_alignment(role_vec: Optional[np.ndarray], perm_vecs: Dict[str, np.ndarray], perms: List[str]):
    """Mean similarity between the role description and each of its permissions,
    plus the permissions sorted from least to most aligned."""
    names = [p for p in sorted(perms) if p in perm_vecs]
    if not names or role_vec is None:
        return None, []
    sims = cosine_similarity(role_vec.reshape(1, -1), np.vstack([perm_vecs[p] for p in names]))[0]
    order = np.argsort(sims, kind="stable")
    return float(np.mean(sims)), [(names[i], float(sims[i])) for i in order]


def tier_cutoffs(values: pd.Series, method: str, quantiles, fixed: dict) -> dict:
    """The score a role needs for HIGH and for MID."""
    if method == "fixed":
        return {"HIGH": float(fixed["HIGH"]), "MID": float(fixed["MID"])}
    valid = values.dropna()
    if valid.empty:
        return {"HIGH": None, "MID": None}
    low_q, high_q = quantiles
    return {"HIGH": round(float(valid.quantile(high_q)), 4), "MID": round(float(valid.quantile(low_q)), 4)}


def to_tier(value, cutoffs: dict) -> Optional[str]:
    if value is None or pd.isna(value) or cutoffs["HIGH"] is None:
        return None
    if value >= cutoffs["HIGH"]:
        return "HIGH"
    return "MID" if value >= cutoffs["MID"] else "LOW"


def flags_for(row: dict, config) -> List[str]:
    """Plain-language warnings an auditor should look at."""
    flags = []
    if row["permissions"] == 1:
        flags.append("single-permission")
    if row["permissions"] >= config.BROAD_MIN_PERMISSIONS and row["cohesion_tier"] == "LOW":
        flags.append("broad")
    if row["alignment_tier"] == "LOW":
        flags.append("off-purpose")
    if row["purpose_alignment"] is None or pd.isna(row["purpose_alignment"]):
        flags.append("no-description")
    if row["holders"] is not None and not pd.isna(row["holders"]) and row["holders"] == 0:
        flags.append("unused")
    return flags


def annotate_catalogue(permissions: pd.DataFrame, role_text: Dict[str, str], config,
                       holders: Optional[Dict[str, int]] = None):
    """One row of scores, tiers and flags per role. Returns (table, cutoffs)."""
    descriptions = permissions[["Permission", "description"]].drop_duplicates(subset=["Permission"])
    roles = sorted(permissions["Role"].unique())
    roles_with_text = [r for r in roles if r in role_text]

    # Role and permission texts are embedded in one call so they share one vector space.
    matrix = embed_texts(descriptions["description"].astype(str).tolist() + [role_text[r] for r in roles_with_text],
                         config.EMBEDDING_BACKEND, config.EMBEDDING_MODEL)
    n_perm = len(descriptions)
    perm_vecs = dict(zip(descriptions["Permission"], matrix[:n_perm]))
    role_vecs = dict(zip(roles_with_text, matrix[n_perm:]))
    perms_of = permissions.groupby("Role")["Permission"].apply(lambda s: sorted(set(s))).to_dict()

    rows = []
    for role in roles:
        perms = perms_of[role]
        alignment, ranked = purpose_alignment(role_vecs.get(role), perm_vecs, perms)
        rows.append({
            "role": role,
            "permissions": len(perms),
            "holders": None if holders is None else int(holders.get(role, 0)),
            "cohesion": role_cohesion(perms, perm_vecs),
            "purpose_alignment": alignment,
            "least_aligned_permissions": "; ".join(f"{p} ({s:.2f})" for p, s in ranked[:config.OFF_PURPOSE_EXAMPLES]),
        })
    table = pd.DataFrame(rows)

    cutoffs = {
        "cohesion": tier_cutoffs(table["cohesion"].astype(float), config.TIER_METHOD,
                                 config.TIER_QUANTILES, config.COHESION_CUTOFFS),
        "purpose_alignment": tier_cutoffs(table["purpose_alignment"].astype(float), config.TIER_METHOD,
                                          config.TIER_QUANTILES, config.ALIGNMENT_CUTOFFS),
    }
    table["cohesion_tier"] = [to_tier(v, cutoffs["cohesion"]) for v in table["cohesion"]]
    table["alignment_tier"] = [to_tier(v, cutoffs["purpose_alignment"]) for v in table["purpose_alignment"]]
    table["flags"] = [", ".join(flags_for(r, config)) for r in table.to_dict("records")]
    for col in ("cohesion", "purpose_alignment"):
        table[col] = table[col].astype(float).round(4)
    return table, cutoffs


def summarise(table: pd.DataFrame, cutoffs: dict) -> dict:
    """Catalogue-level numbers for summary.json."""
    def stats(col):
        v = table[col].dropna()
        return {"mean": round(float(v.mean()), 4) if len(v) else None,
                "median": round(float(v.median()), 4) if len(v) else None,
                "scored_roles": int(len(v))}
    flag_counts: Dict[str, int] = {}
    for flags in table["flags"]:
        for f in filter(None, (x.strip() for x in flags.split(","))):
            flag_counts[f] = flag_counts.get(f, 0) + 1
    return {
        "roles": int(len(table)),
        "permissions_per_role": stats("permissions"),
        "cohesion": stats("cohesion"),
        "purpose_alignment": stats("purpose_alignment"),
        "tier_cutoffs": cutoffs,
        "cohesion_tiers": {t: int((table["cohesion_tier"] == t).sum()) for t in TIERS},
        "alignment_tiers": {t: int((table["alignment_tier"] == t).sum()) for t in TIERS},
        "flags": flag_counts,
    }
