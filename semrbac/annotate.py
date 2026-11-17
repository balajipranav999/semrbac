"""
================================================================================
annotate.py  -  role annotator

Role-quality scores for a role catalogue: cohesion, purpose alignment, tiers
and auditor flags. Works on any catalogue with (role, permission, description)
rows; user data is optional.

    python -m semrbac.annotate --config configs/annotate/azure.json
    python -m semrbac.annotate --config configs/annotate/aws.json

  cohesion           how related a role's permissions are to each other
                     (mean pairwise cosine similarity of their descriptions,
                     computed by the miner's compute_cohesion(); a 1-permission
                     role gets no score here instead of the notebooks' 1.0)
  purpose_alignment  how well a role's permissions match the role's own
                     description (mean cosine similarity role text <-> permission text)
  tiers              HIGH / MID / LOW for both scores
  flags              single-permission, broad, off-purpose, no-description, unused

Results go to outputs/annotate/<config name>/:
    role_scores.csv   one row per role: size, holders, cohesion, purpose alignment,
                      HIGH/MID/LOW tiers, flags, least-aligned permissions
    flagged_roles.csv only the roles with at least one flag
    summary.json      catalogue-level averages, tier counts, cut-offs, flag counts
    config.json       every setting used
================================================================================
"""

import argparse
import os
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from semrbac.data import (DATA_DIR, OUTPUT_ROOT, Settings, check_backend, check_files_exist, count_holders,
                          embed_texts, load_permissions, load_role_descriptions, save_json)
from semrbac.miner.modified import compute_cohesion

TIERS = ("HIGH", "MID", "LOW")
TIER_METHODS = ("quantile", "fixed")


def role_cohesion(perms, perm_vecs) -> Optional[float]:
    """The miner's compute_cohesion(), but None for roles with fewer than two scored permissions."""
    known = [p for p in perms if p in perm_vecs]
    return compute_cohesion(frozenset(known), perm_vecs) if len(known) > 1 else None


# =============================================================================
# SETTINGS
# =============================================================================

class Config(Settings):
    """All annotator settings. The values here are the defaults; JSON files in configs/annotate/ override them."""
    COMPONENT = "annotate"

    def __init__(self):
        self.CONFIG_NAME = "defaults"

        # --- Role catalogue to annotate ---
        # PERMISSIONS_FILE : role, permission, description   (one row per role-permission pair)
        # ROLES_FILE       : role, role description           (optional; needed for purpose alignment)
        # USERS_FILE       : user, role(s)                    (optional; adds holder counts)
        self.DATASET_NAME = "Azure"
        self.PERMISSIONS_FILE = os.path.join(DATA_DIR, "azure", "Azure_Permission_Assignment.csv")
        self.ROLES_FILE = os.path.join(DATA_DIR, "azure", "Azure_Roles_Description.csv")
        self.USERS_FILE = None

        # --- Embedding of descriptions ---
        self.EMBEDDING_BACKEND = "sbert"
        self.EMBEDDING_MODEL = "all-MiniLM-L6-v2"

        # --- Tiers (HIGH / MID / LOW) ---
        # "quantile" : cut at the TIER_QUANTILES of this catalogue (top third = HIGH, ...).
        #              Works with any embedding model; the cut values used are saved.
        # "fixed"    : cut at the fixed scores below.
        self.TIER_METHOD = "quantile"
        self.TIER_QUANTILES = [0.33, 0.67]
        self.COHESION_CUTOFFS = {"HIGH": 0.5, "MID": 0.3}     # used only with "fixed"
        self.ALIGNMENT_CUTOFFS = {"HIGH": 0.5, "MID": 0.3}    # used only with "fixed"

        # --- Auditor flags ---
        self.BROAD_MIN_PERMISSIONS = 20     # "broad" = at least this many permissions AND LOW cohesion
        self.OFF_PURPOSE_EXAMPLES = 3       # least-aligned permissions listed per role

        # --- Output ---
        self.OUTPUT_DIR = os.path.join(OUTPUT_ROOT, "annotate")

    def validate(self):
        if self.TIER_METHOD not in TIER_METHODS:
            raise ValueError(f"TIER_METHOD must be one of {TIER_METHODS}")
        check_backend(self.EMBEDDING_BACKEND)
        check_files_exist(self.PERMISSIONS_FILE, self.ROLES_FILE, self.USERS_FILE)


# =============================================================================
# SCORES
# =============================================================================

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


# =============================================================================
# COMMAND LINE
# =============================================================================

def run_config(config):
    out_dir = os.path.join(config.OUTPUT_DIR, config.CONFIG_NAME)
    os.makedirs(out_dir, exist_ok=True)
    print(f"\n=== {config.DATASET_NAME} catalogue ({config.CONFIG_NAME}) | embedding {config.EMBEDDING_BACKEND}"
          f"{':' + str(config.EMBEDDING_MODEL) if config.EMBEDDING_MODEL else ''} ===")

    print("Loading catalogue...")
    permissions = load_permissions(config.PERMISSIONS_FILE)
    role_text = load_role_descriptions(config.ROLES_FILE)
    holders = count_holders(config.USERS_FILE)
    print(f"  -> {permissions['Role'].nunique()} roles, {permissions['Permission'].nunique()} permissions, "
          f"{len(role_text)} role descriptions{'' if holders is None else ', with user counts'}")

    print("Scoring roles...")
    table, cutoffs = annotate_catalogue(permissions, role_text, config, holders)
    summary = summarise(table, cutoffs)

    table.to_csv(os.path.join(out_dir, "role_scores.csv"), index=False)
    flagged = table[table["flags"] != ""].sort_values(["cohesion", "purpose_alignment"], na_position="last")
    flagged.to_csv(os.path.join(out_dir, "flagged_roles.csv"), index=False)
    save_json(os.path.join(out_dir, "summary.json"), {"dataset": config.DATASET_NAME, **summary})
    save_json(os.path.join(out_dir, "config.json"), config.to_dict())

    print(f"  -> Mean cohesion {summary['cohesion']['mean']} | mean purpose alignment "
          f"{summary['purpose_alignment']['mean']}")
    print(f"  -> Cohesion tiers {summary['cohesion_tiers']} | alignment tiers {summary['alignment_tiers']}")
    print(f"  -> Flags: {summary['flags'] or 'none'}")
    if len(flagged):
        print("\nRoles to review (lowest cohesion first; single-permission roles last):")
        cols = ["role", "permissions", "cohesion", "purpose_alignment", "flags"]
        with pd.option_context("display.width", 200):
            print(flagged[cols].head(10).to_string(index=False))
    print(f"\nResults saved to: {out_dir}")
    return table, summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.annotate",
                                     description="SemRBAC role annotator (role-quality scores)")
    parser.add_argument("--config", nargs="+", required=True,
                        help="one or more JSON configs, e.g. configs/annotate/aws.json")
    args = parser.parse_args(argv)
    print("--- STARTING ROLE ANNOTATOR ---")
    for path in args.config:
        run_config(Config().load_json(path))
    print("\n--- ANNOTATOR FINISHED ---")


if __name__ == "__main__":
    main()
