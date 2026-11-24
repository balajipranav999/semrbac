"""
================================================================================
unmodified.py  -  miner metric 3: the "unmodified metric" (coverage only; the baseline)

The selection rule of the original role-mining method. The rest of the miner
is unchanged, so comparing it with modified.py shows the effect of cohesion:

  same       data (load_data), embedding and K-Means clustering of the
             permissions, FastMiner candidates per cluster, DELTA stopping
             rule, standard and global strategies, scoring
  different  delta_approx_rmp picks the candidate that covers the most
             still-uncovered user-permission pairs. Cohesion is not used, so
             descriptions only decide the clusters, not the roles.

Candidates are sorted by area (size x number of users holding them); each step
picks the candidate covering the most still-uncovered pairs, until
(1 - delta) of the pairs are covered.

The same code as
legacy/Semantic_RBAC_Project/notebooks/UnmodifiedMetrics/UM_sbert.ipynb. UM_glove,
UM_fasttext and UM_word2vec use the same functions; only the embedding differs
(see semrbac/miner/embeddings/). tests/test_miner_notebook_sync.py checks this.

    python -m semrbac.miner --run unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec
================================================================================
"""

# --- imports ---
from typing import Dict, List, Set

import pandas as pd

from semrbac.miner.common import cluster_permissions, fast_miner
from semrbac.miner.embeddings import generate_permission_vectors


def delta_approx_rmp(upa: Dict[str, Set[str]], delta: float, verbose: bool = False) -> List[frozenset[str]]:
    """
    Implements the delta-Approximate Role Mining Problem (Algorithm 3) for a single cluster.
    """
    if not upa: return []

    candidate_roles = fast_miner(upa)
    upa_entries = {(user, perm) for user, perms in upa.items() for perm in perms}
    total_upa_entries = len(upa_entries)

    if total_upa_entries == 0: return []

    target_coverage = total_upa_entries * (1.0 - delta)

    # Calculate weights
    role_areas = {}
    for role in candidate_roles:
        support_count = sum(1 for user_perms in upa.values() if role.issubset(user_perms))
        role_areas[role] = len(role) * support_count

    sorted_candidates = sorted(candidate_roles, key=lambda r: role_areas.get(r, 0), reverse=True)

    final_roles = []
    covered_entries = set()

    while len(covered_entries) < target_coverage and sorted_candidates:
        best_role = None
        best_uncovered_area = -1

        for candidate in sorted_candidates:
            if role_areas.get(candidate, 0) <= best_uncovered_area:
                break

            current_role_entries = {
                (user, perm) for user, perms in upa.items()
                if candidate.issubset(perms) for perm in candidate
            }
            uncovered = current_role_entries - covered_entries

            if len(uncovered) > best_uncovered_area:
                best_uncovered_area = len(uncovered)
                best_role = candidate

        if best_role is None or best_uncovered_area == 0:
            break

        final_roles.append(best_role)

        # Update coverage
        best_role_entries = {
            (user, perm) for user, perms in upa.items()
            if best_role.issubset(perms) for perm in best_role
        }
        covered_entries.update(best_role_entries)
        sorted_candidates.remove(best_role)

    return final_roles

def delta_approx_rmp_global(upa: Dict[str, Set[str]], candidate_roles: Set[frozenset[str]], delta: float) -> List[frozenset[str]]:
    """
    Runs Delta-Approx ONCE on the pooled candidates against the FULL UPA.
    """
    upa_entries = {(u, p) for u, perms in upa.items() for p in perms}
    target_coverage = len(upa_entries) * (1.0 - delta)

    # Pre-calculate role 'Area' (Size * Support)
    role_weights = {}
    for role in candidate_roles:
        if not role: continue
        support = sum(1 for perms in upa.values() if role.issubset(perms))
        role_weights[role] = len(role) * support

    sorted_candidates = sorted(candidate_roles, key=lambda r: role_weights.get(r, 0), reverse=True)
    final_roles = []
    covered_entries = set()

    print(f"Selecting roles from {len(sorted_candidates)} candidates to cover {len(upa_entries)} entries...")

    while len(covered_entries) < target_coverage and sorted_candidates:
        best_role = None
        best_new_coverage = -1

        for role in sorted_candidates:
            if role_weights[role] <= best_new_coverage: continue # Optimization

            users_with_role = [u for u, perms in upa.items() if role.issubset(perms)]
            new_entries = {(u, p) for u in users_with_role for p in role} - covered_entries

            if len(new_entries) > best_new_coverage:
                best_new_coverage = len(new_entries)
                best_role = role

        if not best_role or best_new_coverage == 0:
            break

        final_roles.append(best_role)
        users_with_role = [u for u, perms in upa.items() if best_role.issubset(perms)]
        covered_entries.update({(u, p) for u in users_with_role for p in best_role})
        sorted_candidates.remove(best_role)

    return final_roles

# ==============================================================================
# MAIN ORCHESTRATORS
# ==============================================================================

def semantic_role_miner(upa_df: pd.DataFrame, descriptions_df: pd.DataFrame, num_clusters: int, deltal: float) -> List[frozenset[str]]:
    """Standard Partitioned Role Mining."""
    upa = {u: set(row[row == 1].index) for u, row in upa_df.iterrows()}
    upa = {u: p for u, p in upa.items() if p}

    perm_vectors_dict = generate_permission_vectors(descriptions_df)
    semantic_clusters = cluster_permissions(perm_vectors_dict, num_clusters)

    print("\n[Phase 3] Running Partitioned Role Mining...")
    all_final_roles = []

    for i, cluster in enumerate(semantic_clusters):
        filtered_upa = {}
        for user, perms in upa.items():
            intersection = perms.intersection(cluster)
            if intersection:
                filtered_upa[user] = intersection

        if not filtered_upa: continue

        roles_in_cluster = delta_approx_rmp(filtered_upa, deltal)
        if roles_in_cluster:
            all_final_roles.extend(roles_in_cluster)
            print(f"  Cluster {i+1}: Discovered {len(roles_in_cluster)} roles.")
            print(f"  > Total Roles Discovered across all clusters: {len(all_final_roles)}")

    return all_final_roles

def semantic_role_miner_global(upa_df, descriptions_df, num_clusters, deltal):
    """Optimized Global Selection Role Mining."""
    upa = {u: set(row[row == 1].index) for u, row in upa_df.iterrows()}
    upa = {u: p for u, p in upa.items() if p}

    # Phase 1 & 2
    vectors = generate_permission_vectors(descriptions_df)
    clusters = cluster_permissions(vectors, num_clusters)

    # Phase 3: Mine Candidates per Cluster
    all_candidates = set()
    print("\n--- Phase 3: Mining Candidates per Cluster ---")
    for i, cluster in enumerate(clusters):
        cluster_upa = {}
        for user, perms in upa.items():
            intersection = perms.intersection(cluster)
            if intersection:
                cluster_upa[user] = intersection

        if cluster_upa:
            candidates = fast_miner(cluster_upa)
            all_candidates.update(candidates)
            print(f"  Cluster {i+1}: Generated {len(candidates)} candidate roles.")

    # Phase 4: Global Selection
    print("\n--- Phase 4: Global Role Selection ---")
    final_roles = delta_approx_rmp_global(upa, all_candidates, deltal)
    print(f"  > Final Selected Roles: {len(final_roles)}")

    return final_roles
