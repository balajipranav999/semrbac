"""
report.py  -  evaluate_roles(): every evaluation in one call, so the miner, the
baselines and any saved roles file are scored the same way.

The coverage, Jaccard and cohesion numbers come from the miner functions in
semrbac/miner/common.py. Extra checks (false positives, single-permission
roles, holders) are reported under "extra".
"""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from semrbac.evaluate.checks import role_checks
from semrbac.evaluate.coverage import Assignment, reconstruction
from semrbac.miner.common import calculate_role_cohesion, create_reconstructed_upa, perform_jaccard_mapping


def user_permissions(UPA: pd.DataFrame) -> Dict[str, set]:
    """User -> permissions they hold (same expression as in the notebooks' semantic_role_miner)."""
    upa = {u: set(row[row == 1].index) for u, row in UPA.iterrows()}
    return {u: p for u, p in upa.items() if p}


def ground_truth_cohesion(perm_assign_df: pd.DataFrame, vectors: Dict[str, np.ndarray]) -> float:
    """Mean cohesion of the real roles, as in evaluate_cohesion_comparison."""
    gt_roles_map = perm_assign_df.groupby('Role')['Permission'].apply(frozenset).tolist()
    gt_avg, _ = calculate_role_cohesion(gt_roles_map, vectors, "Ground Truth Roles (Azure)")
    return round(float(gt_avg), 4)


def evaluate_roles(UPA: pd.DataFrame, perm_assign_df: pd.DataFrame, roles: List[frozenset],
                   vectors: Dict[str, np.ndarray], assignment: Optional[Assignment] = None,
                   name: str = "Mined Roles") -> Tuple[dict, pd.DataFrame, list]:
    """Returns (numbers, Jaccard table, cohesion score per role).

    UPA, perm_assign_df : as returned by semrbac.miner.common.load_data
    vectors             : {permission: vector}, used for cohesion
    assignment          : user -> role indexes, only for methods that choose it
                          themselves (Boolean baseline); affects only the "extra" numbers
    """
    roles = [frozenset(r) for r in roles]

    # --- coverage, Jaccard, cohesion ---
    recon_upa = create_reconstructed_upa(UPA, roles)
    original_ones = int(UPA.sum().sum())
    covered_ones = int(recon_upa.sum().sum())
    mapping = perform_jaccard_mapping(roles, perm_assign_df)
    mined_avg, scores = calculate_role_cohesion(roles, vectors, name)

    # --- extra checks ---
    user_perms = user_permissions(UPA)
    multi = [float(s) for r, s in zip(roles, scores) if len(r) > 1]

    numbers = {
        "roles": len(roles),
        "original_assignments": original_ones,
        "covered_assignments": covered_ones,
        "coverage_pct": round(100.0 * covered_ones / original_ones, 2) if original_ones else 0.0,
        "jaccard_mean": round(float(mapping["Jaccard Score"].mean()), 4) if not mapping.empty else None,
        "jaccard_bands": mapping["Coherence"].value_counts().to_dict() if not mapping.empty else {},
        "cohesion_mean": round(float(mined_avg), 4) if roles else None,
        "extra": {
            "cohesion_mean_without_single_permission_roles": round(float(np.mean(multi)), 4) if multi else None,
            "reconstruction": reconstruction(user_perms, roles, assignment),
            "checks": role_checks(user_perms, roles, assignment),
        },
    }
    return numbers, mapping, scores


def summary_row(numbers: dict) -> dict:
    """The headline numbers, for summary tables."""
    extra = numbers["extra"]
    return {
        "roles": numbers["roles"],
        "coverage_pct": numbers["coverage_pct"],
        "jaccard_mean": numbers["jaccard_mean"],
        "cohesion_mean": numbers["cohesion_mean"],
        "cohesion_mean_multi_perm": extra["cohesion_mean_without_single_permission_roles"],
        "false_positives": extra["reconstruction"]["false_positives"],
        "single_permission_roles": extra["checks"]["single_permission_roles"],
    }
