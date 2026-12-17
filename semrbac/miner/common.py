"""
================================================================================
common.py

Functions shared by all MM_* / UM_* notebooks (the same code as in
legacy/Semantic_RBAC_Project/notebooks/ModifiedMetrics/MM_sbert.ipynb).
load_data() is the notebooks'
"PHASE 0" block as a function, so it can be called with any file path.

  load_data                     CSVs -> perm_assign_df, PD, UPA (Phase 0)
  cluster_permissions           K-Means on the permission vectors (Phase 2)
  fast_miner                    candidate roles = user permission sets + their pairwise intersections
  create_reconstructed_upa      UPA rebuilt from the mined roles (for coverage)
  perform_jaccard_mapping       closest real role for each mined role
  calculate_role_cohesion       mean pairwise cosine similarity inside each role
  evaluate_cohesion_comparison  cohesion of mined roles vs the real roles
================================================================================
"""

# --- imports ---
from itertools import combinations
from typing import Dict, List, Set

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity

from semrbac.miner.embeddings import generate_permission_vectors
from semrbac.shared import check_files_exist, require_file


# ==============================================================================
# PHASE 0: DATA LOADING AND UPA MATRIX GENERATION
# ==============================================================================

def load_data(permission_file: str, user_file: str):
    """PHASE 0 of the notebooks, as a function. Returns (perm_assign_df, PD, UPA)."""
    print("--- Phase 0: Loading and Transforming Data ---")

    # 1. Load the raw CSV files
    check_files_exist(permission_file)
    require_file(user_file)
    perm_assign_df = pd.read_csv(permission_file)
    user_assign_df = pd.read_csv(user_file)

    # 2. Standardize Column Names
    # User File: UserPrincipalName -> User, DirectoryRoles -> Role
    user_assign_df = user_assign_df.rename(columns={'UserPrincipalName': 'User', 'DirectoryRoles': 'Role'})

    # Permission File: permission(action) -> Permission, role -> Role
    perm_assign_df = perm_assign_df.rename(columns={'permission(action)': 'Permission', 'role': 'Role'})

    # 3. Create 'Permissions Description' (PD) DataFrame for later use
    PD = perm_assign_df[['Permission', 'description']].drop_duplicates(subset=['Permission'])

    # 4. Explode Users by Role (Handle multiple roles per user)
    # The 'Role' column contains comma-separated values (e.g., "Role A, Role B")
    user_assign_df['Role'] = user_assign_df['Role'].astype(str).str.split(',')
    user_assign_df_exploded = user_assign_df.explode('Role')

    # Strip whitespace from roles
    user_assign_df_exploded['Role'] = user_assign_df_exploded['Role'].str.strip()

    # 5. Merge Users with Permissions
    # Link users to permissions via the Role column
    merged_df = pd.merge(user_assign_df_exploded, perm_assign_df, on='Role', how='inner')

    # 6. Create the UPA Matrix (User x Permission)
    # Crosstab counts occurrences; clip to 1 for binary existence
    UPA = pd.crosstab(merged_df['User'], merged_df['Permission']).clip(upper=1)

    print(f"UPA Matrix created successfully.")
    print(f"Shape: {UPA.shape} (Users: {UPA.shape[0]}, Permissions: {UPA.shape[1]})")

    return perm_assign_df, PD, UPA


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def cluster_permissions(permission_vectors: Dict[str, np.ndarray], num_clusters: int) -> List[Set[str]]:
    """Clusters permissions into k semantic groups using K-Means."""
    print(f"[Phase 2] Clustering permissions into {num_clusters} semantic groups...")
    perms = list(permission_vectors.keys())
    vectors = np.array(list(permission_vectors.values()))

    kmeans = KMeans(n_clusters=num_clusters, random_state=42, n_init='auto')
    kmeans.fit(vectors)

    clusters = [set() for _ in range(num_clusters)]
    for p, label in zip(perms, kmeans.labels_):
        clusters[label].add(p)

    return clusters

def fast_miner(upa: Dict[str, Set[str]]) -> Set[frozenset[str]]:
    """Mines candidate roles by intersecting user permissions."""
    init_roles = {frozenset(perms) for perms in upa.values() if perms}
    gen_roles = set()
    # Intersect pairs to find common patterns
    for role1, role2 in combinations(init_roles, 2):
        intersection = role1.intersection(role2)
        if intersection:
            gen_roles.add(intersection)
    return init_roles.union(gen_roles)


def create_reconstructed_upa(original_upa_df, mined_roles):
    """Creates a UPA matrix from mined roles for comparison."""
    users = original_upa_df.index
    perms = original_upa_df.columns
    recon_df = pd.DataFrame(0, index=users, columns=perms)
    user_perms_map = {u: set(row[row == 1].index) for u, row in original_upa_df.iterrows()}

    for user in users:
        actual_perms = user_perms_map.get(user, set())
        assigned_perms = set()
        for role in mined_roles:
            if role.issubset(actual_perms):
                assigned_perms.update(role)
        if assigned_perms:
            recon_df.loc[user, list(assigned_perms)] = 1
    return recon_df

# ==============================================================================
# EVALUATION FUNCTIONS
# ==============================================================================

def perform_jaccard_mapping(mined_roles: List[frozenset], ground_truth_df: pd.DataFrame):
    """
    Compares mined roles against Ground Truth roles from the original data
    using the Jaccard Similarity Index.
    """
    print("\n" + "="*70 + "\nJACCARD MAPPING: MINED ROLES VS. GROUND TRUTH\n" + "="*70)

    # 1. Extract Ground Truth Roles: Group permissions by their original Role name
    gt_roles_map = ground_truth_df.groupby('Role')['Permission'].apply(set).to_dict()

    mapping_results = []

    for i, m_role in enumerate(mined_roles):
        best_match = None
        max_jaccard = 0.0

        # 2. Compare each mined role against every ground truth role
        for gt_role_name, gt_perms in gt_roles_map.items():
            intersection = len(m_role.intersection(gt_perms))
            union = len(m_role.union(gt_perms))

            jaccard = intersection / union if union > 0 else 0

            if jaccard > max_jaccard:
                max_jaccard = jaccard
                best_match = gt_role_name

        mapping_results.append({
            "Mined Role ID": f"Role_{i+1}",
            "Mined Size": len(m_role),
            "Best GT Match": best_match if best_match else "No Match",
            "Jaccard Score": round(max_jaccard, 4),
            "Coherence": "High" if max_jaccard > 0.7 else ("Medium" if max_jaccard > 0.3 else "Low")
        })

    # 3. Create a summary DataFrame
    mapping_df = pd.DataFrame(mapping_results)

    # Display the top matches
    if not mapping_df.empty:
        print(mapping_df.sort_values(by="Jaccard Score", ascending=False).head(20).to_string(index=False))
        # Calculate Average Coherence
        avg_jaccard = mapping_df['Jaccard Score'].mean()
        print(f"\nAverage Jaccard Similarity across all mined roles: {avg_jaccard:.4f}")
    else:
        print("No roles found to map.")

    return mapping_df

def calculate_role_cohesion(roles: List[frozenset], perm_vectors: Dict[str, np.ndarray], role_source_name: str):
    """
    Calculates the average pairwise cosine similarity for permissions within each role.
    """
    print(f"\n--- Analyzing Semantic Cohesion: {role_source_name} ---")

    cohesion_scores = []

    for i, role in enumerate(roles):
        if len(role) <= 1:
            # Roles with 0 or 1 permission are perfectly cohesive by definition
            cohesion_scores.append(1.0)
            continue

        # Get vectors for permissions in this role
        # Filter out permissions that might be missing from the vector dict (sanity check)
        vectors = [perm_vectors[p] for p in role if p in perm_vectors]

        if len(vectors) < 2:
            cohesion_scores.append(1.0)
            continue

        # Stack vectors into a matrix
        vec_matrix = np.vstack(vectors)

        # Calculate Cosine Similarity Matrix
        sim_matrix = cosine_similarity(vec_matrix)

        # We only care about the upper triangle (excluding diagonal) to get unique pairs
        upper_tri_indices = np.triu_indices_from(sim_matrix, k=1)
        avg_sim = np.mean(sim_matrix[upper_tri_indices])

        cohesion_scores.append(avg_sim)

    # Calculate Statistics
    if cohesion_scores:
        avg_cohesion = np.mean(cohesion_scores)
        print(f"Total Roles: {len(roles)}")
        print(f"Average Semantic Cohesion: {avg_cohesion:.4f}")
        print(f"  > Min: {min(cohesion_scores):.4f}")
        print(f"  > Max: {max(cohesion_scores):.4f}")
        return avg_cohesion, cohesion_scores
    else:
        print("No roles to analyze.")
        return 0.0, []

def evaluate_cohesion_comparison(mined_roles: List[frozenset],
                                 ground_truth_df: pd.DataFrame,
                                 descriptions_df: pd.DataFrame):
    """
    Compares the Semantic Cohesion of Mined Roles vs. Ground Truth Roles.
    """
    print("\n" + "="*70 + "\nSEMANTIC COHESION EVALUATION\n" + "="*70)

    # 1. Regenerate Vectors (Ensure we have them available)
    vectors = generate_permission_vectors(descriptions_df)

    # 2. Prepare Ground Truth Roles (Group by Role Name)
    gt_roles_map = ground_truth_df.groupby('Role')['Permission'].apply(frozenset).tolist()

    # 3. Calculate Cohesion for Ground Truth
    gt_avg, gt_scores = calculate_role_cohesion(gt_roles_map, vectors, "Ground Truth Roles (Azure)")

    # 4. Calculate Cohesion for Mined Roles
    mined_avg, mined_scores = calculate_role_cohesion(mined_roles, vectors, "Mined Roles (AI Generated)")

    # 5. Final Comparison
    print("\n--- Final Verdict ---")
    if mined_avg > gt_avg:
        print(f"SUCCESS: Mined roles are more semantically consistent ({mined_avg:.3f}) than original roles ({gt_avg:.3f}).")
    else:
        print(f"INSIGHT: Mined roles are more functional/heterogeneous ({mined_avg:.3f}) than original roles ({gt_avg:.3f}).")
