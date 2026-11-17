"""
checks.py  -  sanity checks on a set of roles

  single-permission roles  roles with exactly one permission (cohesion gives
                           them 1.0, which raises the average)
  holder counts            how many users get each role; a role nobody gets is
                           dead weight, a role only one user gets is barely a role
"""

from typing import Dict, List, Optional, Set

from semrbac.evaluate.coverage import Assignment, assign_roles

Role = frozenset


def holder_counts(user_perms: Dict[str, Set[str]], roles: List[Role],
                  assignment: Optional[Assignment] = None) -> List[int]:
    """Number of users assigned to each role (same order as `roles`)."""
    if assignment is None:
        assignment = assign_roles(user_perms, roles)
    counts = [0] * len(roles)
    for idx in assignment.values():
        for i in idx:
            counts[i] += 1
    return counts


def role_checks(user_perms: Dict[str, Set[str]], roles: List[Role],
                assignment: Optional[Assignment] = None) -> dict:
    holders = holder_counts(user_perms, roles, assignment)
    sizes = [len(r) for r in roles]
    return {
        "single_permission_roles": sum(1 for s in sizes if s == 1),
        "roles_without_holders": sum(1 for h in holders if h == 0),
        "roles_with_one_holder": sum(1 for h in holders if h == 1),
        "mean_role_size": round(sum(sizes) / len(sizes), 2) if sizes else None,
        "mean_holders": round(sum(holders) / len(holders), 2) if holders else None,
    }
