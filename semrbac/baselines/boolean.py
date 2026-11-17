"""
boolean.py  -  Boolean baseline

Treats the UPA as a 0/1 matrix (users x permissions) and looks for a small set
of roles whose combination rebuilds it:

  1. Candidates: for every permission i, a candidate role holds every permission j
     that most holders of i also hold (share >= tau).
  2. Greedy: repeatedly add the candidate that explains the most user-permission
     pairs, minus a penalty for pairs it would add that a user did not have.
     A user gets the role only if that helps for that user.
  3. Stop at MAX_ROLES or when no candidate helps.

Unlike the other methods, this baseline may give a user a permission they did
not have: these show up as false positives in the evaluation.
"""

from typing import Dict, List, Set, Tuple

import numpy as np


def mine_boolean(user_perms: Dict[str, Set[str]], tau: float = 0.8, bonus: float = 1.0, penalty: float = 1.0,
                 max_roles: int = 200) -> Tuple[List[frozenset], Dict[str, List[int]]]:
    """Returns (roles, assignment user -> role indexes)."""
    users = sorted(user_perms)
    perms = sorted(set().union(*user_perms.values())) if user_perms else []
    if not users or not perms:
        return [], {}
    col = {p: j for j, p in enumerate(perms)}
    C = np.zeros((len(users), len(perms)), dtype=np.float32)
    for i, u in enumerate(users):
        C[i, [col[p] for p in user_perms[u]]] = 1.0

    # 1. Association matrix -> one candidate per permission (duplicates removed, order kept).
    co = C.T @ C                                          # co[i, j] = users holding both i and j
    held = np.diag(co).copy()
    conf = co / np.maximum(held[:, None], 1.0)
    A = (conf >= tau - 1e-9).astype(np.float32)
    _, first = np.unique(A, axis=0, return_index=True)
    A = A[np.sort(first)]
    A = A[A.sum(axis=1) > 0]
    print(f"  -> {len(A)} Boolean candidates (tau={tau})")

    # 2. Greedy cover.
    covered = np.zeros_like(C)                            # 1 where some chosen role already grants the pair
    roles: List[frozenset] = []
    assignment: Dict[str, List[int]] = {}
    while len(roles) < max_roles:
        new_ones = (C * (1 - covered)) @ A.T              # per user x candidate: held pairs newly covered
        new_zeros = ((1 - C) * (1 - covered)) @ A.T       # per user x candidate: pairs that were not there
        gain = bonus * new_ones - penalty * new_zeros
        total = np.clip(gain, 0, None).sum(axis=0)        # each user takes the role only if it helps them
        best = int(np.argmax(total))
        if total[best] <= 0:
            break
        takers = np.where(gain[:, best] > 0)[0]
        covered[np.ix_(takers, np.where(A[best] > 0)[0])] = 1.0
        idx = len(roles)
        roles.append(frozenset(perms[j] for j in np.where(A[best] > 0)[0]))
        for i in takers:
            assignment.setdefault(users[i], []).append(idx)
        A = np.delete(A, best, axis=0)
        if len(A) == 0:
            break
    return roles, assignment
