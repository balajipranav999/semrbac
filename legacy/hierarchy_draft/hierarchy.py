"""Stage 2: a two-level role hierarchy built on top of the mined (junior) roles.

1. Assignment   - each user gets every role whose permissions they fully hold.
2. Option A     - record containment links; drop roles a user holds inside a bigger role they also hold.
3. Option B     - mine senior roles (groups of juniors held together) with FastMiner and pick them
                  greedily by the number of user-role assignments they save.

Every model is checked to give each user exactly the permissions of the flat model, never more.
"""

import heapq
import logging
from collections import defaultdict
from typing import Dict, List, Set

from semrbac.miner.delta_approx import Role
from semrbac.miner.fastminer import fast_miner

log = logging.getLogger(__name__)


def build_user_role_assignment(user_perms: Dict[str, Set[str]], roles: List[Role]) -> Dict[str, List[int]]:
    """Each user gets every role (by index) whose permissions they fully hold."""
    return {u: [i for i, r in enumerate(roles) if r and r <= perms] for u, perms in user_perms.items()}


def subset_hierarchy(sets: List[Role]):
    """Direct parent -> child links (strict containment, implied links removed). Returns (children, parents)."""
    n = len(sets)
    contains = {i: {j for j in range(n) if j != i and sets[j] < sets[i]} for i in range(n)}
    children = {i: {j for j in contains[i] if not any(j in contains[k] for k in contains[i] if k != j)}
                for i in range(n)}
    parents: Dict[int, Set[int]] = {i: set() for i in range(n)}
    for p, kids in children.items():
        for c in kids:
            parents[c].add(p)
    return children, parents


def own_permissions(sets: List[Role], children: Dict[int, Set[int]]) -> List[Role]:
    """Permissions each role adds on top of what it inherits from its children."""
    return [s - frozenset().union(*[sets[c] for c in children[i]]) if children[i] else s
            for i, s in enumerate(sets)]


def keep_most_senior(ua: Dict[str, List[int]], sets: List[Role]) -> Dict[str, List[int]]:
    """Drops every held role that is strictly inside another role the same user holds."""
    return {u: [i for i in held if not any(sets[i] < sets[j] for j in held if j != i)] for u, held in ua.items()}


def perms_from_assignment(ua: Dict[str, List[int]], sets: List[Role]) -> Dict[str, frozenset]:
    """Union of the permissions of every role assigned to each user."""
    return {u: frozenset().union(*[sets[i] for i in held]) if held else frozenset() for u, held in ua.items()}


def mine_senior_roles(ua: Dict[str, List[int]], juniors: List[Role], junior_clusters: List[Set[int]],
                      min_support: int = 2, min_juniors: int = 2, require_cross_cluster: bool = False,
                      w_role: float = 1.0, w_edge: float = 1.0):
    """Mines senior roles (groups of junior ids). Returns (seniors, assigned, n_candidates)."""
    user_juniors = {u: frozenset(h) for u, h in ua.items() if h}
    holders_of = defaultdict(set)
    for u, held in user_juniors.items():
        for j in held:
            holders_of[j].add(u)
    junior_sets = set(juniors)

    candidates = {}
    for group in sorted(fast_miner(user_juniors), key=lambda s: tuple(sorted(s))):
        if len(group) < min_juniors:
            continue
        if require_cross_cluster and len(set().union(*[junior_clusters[j] for j in group])) < 2:
            continue
        holders = set.intersection(*[holders_of[j] for j in group])
        if len(holders) < min_support:
            continue
        if frozenset().union(*[juniors[j] for j in group]) in junior_sets:
            continue
        candidates[group] = holders

    covered = set()   # (user, junior) pairs already handled by a chosen senior

    def gain_of(group):
        saving, users = 0, []
        for u in candidates[group]:
            k = sum(1 for j in group if (u, j) not in covered)
            if k >= 2:                      # k separate assignments become 1
                saving += k - 1
                users.append(u)
        return saving - (w_role + w_edge * len(group)), users

    # Lazy greedy: gains only fall as pairs get covered, so only the current best is recomputed.
    heap = [(-g, sorted(s), s) for s in candidates for g in [gain_of(s)[0]] if g > 0]
    heapq.heapify(heap)
    seniors, assigned = [], defaultdict(list)
    while heap:
        _, _, group = heapq.heappop(heap)
        gain, users = gain_of(group)
        if gain <= 0:
            continue
        if heap and gain < -heap[0][0]:
            heapq.heappush(heap, (-gain, sorted(group), group))
            continue
        sid = len(seniors)
        seniors.append(group)
        for u in users:
            assigned[u].append(sid)
            covered.update((u, j) for j in group)
    return seniors, assigned, len(candidates)


def build_hierarchy(name: str, juniors: List[Role], user_perms: Dict[str, Set[str]],
                    cluster_of: Dict[str, int], params: dict) -> dict:
    """Runs all three steps on one list of mined roles. Returns the flat, Option A and full hierarchy models."""
    juniors = list(juniors)
    nj = len(juniors)

    ua_flat = build_user_role_assignment(user_perms, juniors)
    flat_perms = perms_from_assignment(ua_flat, juniors)

    jchildren, _ = subset_hierarchy(juniors)
    ua_a = keep_most_senior(ua_flat, juniors)
    assert perms_from_assignment(ua_a, juniors) == flat_perms, f"{name}: Option A changed someone's permissions"

    junior_clusters = [{cluster_of[p] for p in r if p in cluster_of} for r in juniors]
    seniors, assigned, n_cand = mine_senior_roles(ua_a, juniors, junior_clusters, **params)
    senior_perms = [frozenset().union(*[juniors[j] for j in s]) for s in seniors]
    all_sets = juniors + senior_perms

    final = {}
    for u, held in ua_a.items():
        sids = assigned.get(u, [])
        covered_j = set().union(*[seniors[s] for s in sids]) if sids else set()
        final[u] = [nj + s for s in sids] + [j for j in held if j not in covered_j]
    final = keep_most_senior(final, all_sets)
    new_perms = perms_from_assignment(final, all_sets)
    assert new_perms == flat_perms, f"{name}: hierarchy changed someone's permissions"
    assert all(new_perms[u] <= user_perms[u] for u in new_perms), f"{name}: over-privilege detected"
    children, _ = subset_hierarchy(all_sets)

    log.info("%s: %d junior roles -> %d senior candidates -> %d senior roles (checks passed)",
             name, nj, n_cand, len(seniors))
    return {
        "name": name, "juniors": juniors, "seniors": seniors, "senior_perms": senior_perms, "all_sets": all_sets,
        "flat": {"sets": juniors, "ua": ua_flat, "children": {i: set() for i in range(nj)}, "n_juniors": nj},
        "option_a": {"sets": juniors, "ua": ua_a, "children": jchildren, "n_juniors": nj},
        "hierarchy": {"sets": all_sets, "ua": final, "children": children, "n_juniors": nj},
    }
