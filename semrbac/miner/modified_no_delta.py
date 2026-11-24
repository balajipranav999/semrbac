"""
================================================================================
modified_no_delta.py  -  miner metric 2: the modified metric without a coverage target

The same code as
legacy/Semantic_RBAC_Project/notebooks/ModifiedMetrics/MM_sbert_experiments.ipynb.

Same score as modified.py (alpha * new coverage + (1 - alpha) * cohesion), but
there is no delta: selection goes on until the best candidate adds 1 pair or
fewer. The functions therefore take no delta / deltal argument, and the
miner reaches almost full coverage with more, less cohesive roles.

    python -m semrbac.miner --run modified_sbert_no_delta
================================================================================
"""

# --- imports ---
from typing import Dict, List, Set

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from semrbac.miner.common import cluster_permissions, fast_miner
from semrbac.miner.embeddings import generate_permission_vectors


def compute_cohesion(role: frozenset, permission_vectors: Dict[str, np.ndarray]) -> float:
    if len(role) <= 1:
        return 1.0
    vecs = [permission_vectors[p] for p in role if p in permission_vectors]
    if len(vecs) <= 1:
        return 1.0
    sim_matrix = cosine_similarity(vecs)
    n = len(vecs)
    avg_sim = (np.sum(sim_matrix) - n) / (n * (n - 1))
    return float(avg_sim)

def delta_approx_rmp(upa: Dict[str, Set[str]], permission_vectors: Dict[str, np.ndarray] = None, alpha: float = 0.5, verbose: bool = False) -> List[frozenset]:
    """Implements the delta-Approximate Role Mining Problem (Algorithm 3) for a single cluster."""
    if not upa: return []

    candidate_roles = fast_miner(upa)
    upa_entries = {(user, perm) for user, perms in upa.items() for perm in perms}
    total_upa_entries = len(upa_entries)

    if total_upa_entries == 0: return []

    role_cohesion = {}
    for role in candidate_roles:
        if permission_vectors is not None:
            role_cohesion[role] = compute_cohesion(role, permission_vectors)
        else:
            role_cohesion[role] = 1.0

    sorted_candidates = list(candidate_roles) # we remove early stopping since score is combined

    final_roles = []
    covered_entries = set()

    while sorted_candidates:
        best_role = None
        best_score = -1.0
        best_new_coverage = 0

        total_uncovered_remaining = total_upa_entries - len(covered_entries)
        if total_uncovered_remaining == 0:
            break

        for candidate in sorted_candidates:
            current_role_entries = {
                (user, perm) for user, perms in upa.items()
                if candidate.issubset(perms) for perm in candidate
            }
            uncovered = current_role_entries - covered_entries
            new_cov = len(uncovered)
            
            # Skip candidates with zero new coverage
            if new_cov == 0:
                continue

            norm_cov = new_cov / total_uncovered_remaining
            coh = role_cohesion[candidate]
            score = alpha * norm_cov + (1.0 - alpha) * coh

            if score > best_score:
                best_score = score
                best_role = candidate
                best_new_coverage = new_cov

        if best_role is None or best_new_coverage <= 1:
            break

        final_roles.append(best_role)

        best_role_entries = {
            (user, perm) for user, perms in upa.items()
            if best_role.issubset(perms) for perm in best_role
        }
        covered_entries.update(best_role_entries)
        sorted_candidates.remove(best_role)

    return final_roles

def delta_approx_rmp_global(upa: Dict[str, Set[str]], candidate_roles: Set[frozenset], permission_vectors: Dict[str, np.ndarray] = None, alpha: float = 0.5) -> List[frozenset]:
    """Runs Delta-Approx ONCE on the pooled candidates against the FULL UPA."""
    upa_entries = {(u, p) for u, perms in upa.items() for p in perms}
    total_upa_entries = len(upa_entries)

    role_cohesion = {}
    for role in candidate_roles:
        if not role: continue
        if permission_vectors is not None:
            role_cohesion[role] = compute_cohesion(role, permission_vectors)
        else:
            role_cohesion[role] = 1.0

    sorted_candidates = [r for r in candidate_roles if r]
    final_roles = []
    covered_entries = set()

    print(f"Selecting roles from {len(sorted_candidates)} candidates to cover {total_upa_entries} entries...")

    while sorted_candidates:
        best_role = None
        best_score = -1.0
        best_new_coverage = 0

        total_uncovered_remaining = total_upa_entries - len(covered_entries)
        if total_uncovered_remaining == 0:
            break

        for role in sorted_candidates:
            users_with_role = [u for u, perms in upa.items() if role.issubset(perms)]
            new_entries = {(u, p) for u in users_with_role for p in role} - covered_entries
            new_cov = len(new_entries)
            
            # Skip candidates with zero new coverage
            if new_cov == 0:
                continue

            norm_cov = new_cov / total_uncovered_remaining
            coh = role_cohesion[role]
            score = alpha * norm_cov + (1.0 - alpha) * coh

            if score > best_score:
                best_score = score
                best_role = role
                best_new_coverage = new_cov

        if not best_role or best_new_coverage <= 1:
            break

        final_roles.append(best_role)
        users_with_role = [u for u, perms in upa.items() if best_role.issubset(perms)]
        covered_entries.update({(u, p) for u in users_with_role for p in best_role})
        sorted_candidates.remove(best_role)

    return final_roles

def semantic_role_miner(upa_df: pd.DataFrame, descriptions_df: pd.DataFrame, num_clusters: int) -> List[frozenset]:
    """Standard Partitioned Role Mining."""
    upa = {u: set(row[row == 1].index) for u, row in upa_df.iterrows()}
    upa = {u: p for u, p in upa.items() if p}

    perm_vectors_dict = generate_permission_vectors(descriptions_df)
    semantic_clusters = cluster_permissions(perm_vectors_dict, num_clusters)

    print("[Phase 3] Running Partitioned Role Mining...")
    all_final_roles = []

    for i, cluster in enumerate(semantic_clusters):
        filtered_upa = {}
        for user, perms in upa.items():
            intersection = perms.intersection(cluster)
            if intersection:
                filtered_upa[user] = intersection

        if not filtered_upa: continue

        roles_in_cluster = delta_approx_rmp(filtered_upa, permission_vectors=perm_vectors_dict, alpha=0.5)
        if roles_in_cluster:
            all_final_roles.extend(roles_in_cluster)
            print(f"  Cluster {i+1}: Discovered {len(roles_in_cluster)} roles.")
            print(f"  > Total Roles Discovered across all clusters: {len(all_final_roles)}")

    return all_final_roles

def semantic_role_miner_global(upa_df, descriptions_df, num_clusters):
    """Optimized Global Selection Role Mining."""
    upa = {u: set(row[row == 1].index) for u, row in upa_df.iterrows()}
    upa = {u: p for u, p in upa.items() if p}

    vectors = generate_permission_vectors(descriptions_df)
    clusters = cluster_permissions(vectors, num_clusters)

    all_candidates = set()
    print("--- Phase 3: Mining Candidates per Cluster ---")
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

    print("--- Phase 4: Global Role Selection ---")
    final_roles = delta_approx_rmp_global(upa, all_candidates, permission_vectors=vectors, alpha=0.5)
    print(f"  > Final Selected Roles: {len(final_roles)}")

    return final_roles
