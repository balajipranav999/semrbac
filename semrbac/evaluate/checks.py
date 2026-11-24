"""
checks.py  -  sanity checks on a set of roles

  single-permission roles  roles with exactly one permission (cohesion gives
                           them 1.0, which raises the average)
  holder counts            the number of users holding all of each role's permissions (the
                           same rule coverage uses); a role nobody holds is dead
                           weight, a role only one user holds is barely a role
"""

from typing import Dict, List, Set

Role = frozenset


def holder_counts(user_perms: Dict[str, Set[str]], roles: List[Role]) -> List[int]:
    """Number of users holding every permission of each role (same order as `roles`)."""
    return [sum(1 for perms in user_perms.values() if r and r <= perms) for r in roles]


def role_checks(user_perms: Dict[str, Set[str]], roles: List[Role]) -> dict:
    holders = holder_counts(user_perms, roles)
    sizes = [len(r) for r in roles]
    return {
        "single_permission_roles": sum(1 for s in sizes if s == 1),
        "roles_without_holders": sum(1 for h in holders if h == 0),
        "roles_with_one_holder": sum(1 for h in holders if h == 1),
        "mean_role_size": round(sum(sizes) / len(sizes), 2) if sizes else None,
        "mean_holders": round(sum(holders) / len(holders), 2) if holders else None,
    }
