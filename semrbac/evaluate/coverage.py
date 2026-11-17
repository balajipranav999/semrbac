"""
coverage.py  -  access added or missed by a set of roles

Coverage (create_reconstructed_upa) gives a user a role only when
they already hold all of its permissions, so it can never add access. Methods
that decide themselves who gets a role (the Boolean and LLM baselines) can add
access a user never had. This file counts that:

  assign_roles    which user gets which role
  reconstruction  true positives, false positives (access added), false negatives
"""

from typing import Dict, List, Optional, Set

Role = frozenset
UserPerms = Dict[str, Set[str]]
Assignment = Dict[str, List[int]]          # user -> indexes into the role list


def assign_roles(user_perms: UserPerms, roles: List[Role], min_overlap: float = 1.0) -> Assignment:
    """A user gets a role when they hold at least `min_overlap` of its permissions.
    1.0 (default) = they hold all of them, as in create_reconstructed_upa."""
    out: Assignment = {}
    for user, perms in user_perms.items():
        out[user] = [i for i, r in enumerate(roles)
                     if r and len(r & perms) / len(r) >= min_overlap - 1e-12]
    return out


def reconstruction(user_perms: UserPerms, roles: List[Role],
                   assignment: Optional[Assignment] = None) -> dict:
    """Compares the access the roles grant with the access in the data.

    true positives  : held pairs the roles grant
    false positives : pairs the roles grant that the user did not have
    false negatives : held pairs the roles do not grant
    accuracy        : 1 - (false positives + false negatives) / held pairs
    """
    if assignment is None:
        assignment = assign_roles(user_perms, roles)
    tp = fp = fn = 0
    for user, perms in user_perms.items():
        granted: Set[str] = set()
        for i in assignment.get(user, []):
            granted |= roles[i]
        tp += len(granted & perms)
        fp += len(granted - perms)
        fn += len(perms - granted)
    total = tp + fn
    return {
        "true_positives": tp, "false_positives": fp, "false_negatives": fn,
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / total, 4) if total else None,
        "reconstruction_accuracy": round(1.0 - (fp + fn) / total, 4) if total else None,
        "user_role_assignments": sum(len(v) for v in assignment.values()),
    }
