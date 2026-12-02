"""One table of metrics for flat and hierarchical role models (Stage 2 evaluation)."""

from typing import Dict, List, Optional, Set

import numpy as np

from semrbac.evaluate import jaccard, role_cohesion
from hierarchy import own_permissions, perms_from_assignment


def azure_side_jaccard(mined: List[frozenset], ground_truth: List[frozenset]) -> List[float]:
    """For each ground-truth role, its best Jaccard against the mined roles."""
    return [max((jaccard(g, r) for r in mined), default=0.0) for g in ground_truth]


def _mean(xs) -> Optional[float]:
    xs = [x for x in xs if x is not None]
    return round(float(np.mean(xs)), 4) if xs else None


def evaluate_model(label: str, model: dict, user_perms: Dict[str, Set[str]], gt_roles: List[frozenset],
                   gt_used_idx: List[int], vectors, singleton_cohesion=None, is_ground_truth: bool = False,
                   match_threshold: float = 0.7) -> dict:
    """Coverage, Jaccard (both directions), cohesion, assignment counts and weighted structural complexity."""
    sets, ua, children, nj = model["sets"], model["ua"], model["children"], model["n_juniors"]
    juniors, seniors = sets[:nj], sets[nj:]
    total = sum(len(p) for p in user_perms.values())
    got = perms_from_assignment(ua, sets)
    covered = sum(len(got.get(u, frozenset()) & user_perms[u]) for u in user_perms)
    per_user = [len(ua.get(u, [])) for u in user_perms]
    ua_links = sum(per_user)
    pa_own = sum(len(s) for s in own_permissions(sets, children))
    links = sum(len(v) for v in children.values())
    best_vs_gt = lambda rs: [max((jaccard(r, g) for g in gt_roles), default=0.0) for r in rs]
    az = azure_side_jaccard(sets, gt_roles)
    coh = [role_cohesion(r, vectors, singleton_cohesion) for r in sets]
    skip = is_ground_truth
    return {
        "model": label,
        "roles_total": len(sets),
        "roles_junior": nj,
        "roles_senior": len(seniors),
        "coverage_pct": round(100 * covered / total, 2) if total else 0.0,
        "jaccard_role_side": None if skip else _mean(best_vs_gt(sets)),
        "jaccard_role_side_juniors": None if skip else _mean(best_vs_gt(juniors)),
        "jaccard_role_side_seniors": None if skip else _mean(best_vs_gt(seniors)),
        "jaccard_gt_side_assigned": None if skip else _mean([az[i] for i in gt_used_idx]),
        f"gt_assigned_matched_ge_{match_threshold}": None if skip else sum(1 for i in gt_used_idx if az[i] >= match_threshold),
        f"gt_all_matched_ge_{match_threshold}": None if skip else sum(1 for x in az if x >= match_threshold),
        "cohesion_all": _mean(coh),
        "cohesion_juniors": _mean(coh[:nj]),
        "cohesion_seniors": _mean(coh[nj:]),
        "user_role_assignments": ua_links,
        "roles_per_user_mean": round(float(np.mean(per_user)), 2) if per_user else 0.0,
        "roles_per_user_median": float(np.median(per_user)) if per_user else 0.0,
        "users_with_one_role": sum(1 for n in per_user if n == 1),
        "role_permission_entries": pa_own,
        "hierarchy_links": links,
        "wsc": len(sets) + ua_links + pa_own + links,
    }
