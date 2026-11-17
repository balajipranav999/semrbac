"""
================================================================================
pipeline_namespace.py

Contains the NamespacePipeline class. This pipeline's job is to build the
canonical assets. It performs a three-step process:

1.  Generate: Use the LLMGenerator to create a "bag of permissions" from
    many roles, saving each role's "draft" to a file.
2.  De-duplicate: Cluster all permissions in the "bag" to create a
    canonical, de-duplicated master list (canonical_permission_namespace.csv).
3.  Standardize: Re-map all "draft" permissions to their closest match
    in the canonical namespace, saving the final, clean mapping
    (final_role_permission_map.json).
================================================================================
"""

import os
import json
import pandas as pd
import numpy as np
from sentence_transformers import util
from sklearn.metrics.pairwise import cosine_similarity


class NamespacePipeline:
    """
    Orchestrates the creation, de-duplication, and standardization
    of the permission namespace.
    """

    def __init__(self, config, sbert_model, generator, all_roles_data):
        self.config = config
        self.sbert_model = sbert_model
        self.generator = generator
        self.all_roles_data = all_roles_data
        print("NamespacePipeline initialized.")

    def run(self):
        """Executes the full namespace creation pipeline."""
        print(f"\n=== STARTING NAMESPACE PIPELINE ===")

        # Step 1: Generate drafts and the "bag of permissions"
        raw_permissions_bag = self._generate_drafts()
        if not raw_permissions_bag:
            print("!! ERROR: No permissions were generated. Aborting namespace pipeline.")
            return

        # Step 2: De-duplicate the bag into a canonical namespace
        self._build_canonical_namespace(raw_permissions_bag)

        # Step 3: Standardize draft files against the canonical namespace
        self._standardize_roles()

        print(f"\n=== NAMESPACE PIPELINE COMPLETE ===")
        print(f"Final standardized map saved to: {self.config.FINAL_ROLE_PERMISSION_MAP_FILE}")

    def _generate_drafts(self):
        """
        Phase 1: Generate draft permissions for all roles.
        Saves each role's draft to DRAFT_PERMISSIONS_DIR and returns the
        full "bag" of all permissions generated.
        """
        print(f"\n--- Phase 1: Generating draft permissions for {self.config.NUM_ROLES_FOR_NAMESPACE} roles ---")
        roles_to_process = list(self.all_roles_data.items())[:self.config.NUM_ROLES_FOR_NAMESPACE]
        all_raw_permissions = []

        for role_name, data in roles_to_process:
            predicted_permissions = self.generator.generate_permissions(
                role_name=role_name,
                role_description=data['description'],
                ground_truth_count=len(data['permissions'])  # Use GT count as target
            )

            if predicted_permissions:
                # 1. Save draft file for this role
                role_file_path = os.path.join(self.config.DRAFT_PERMISSIONS_DIR, f"{role_name}.txt")
                with open(role_file_path, 'w', encoding='utf-8') as f:
                    for perm in predicted_permissions:
                        f.write(f"{perm}\n")

                # 2. Add to the main "bag"
                all_raw_permissions.extend(predicted_permissions)

        print(f"  -> Phase 1 Complete. Collected {len(all_raw_permissions)} raw permissions.")
        return all_raw_permissions

    def _build_canonical_namespace(self, permission_list):
        """
        Phase 2: De-duplicate the 'bag of permissions' using clustering.
        Saves the result to CANONICAL_NAMESPACE_FILE.
        """
        print(f"\n--- Phase 2: De-duplicating {len(permission_list)} total permissions ---")
        if not permission_list:
            print("  -> No permissions to de-duplicate.")
            return

        # Get unique strings first to reduce computation
        unique_perms = sorted(list(set(permission_list)))
        print(f"  -> Found {len(unique_perms)} unique permission strings.")

        print("  -> Generating SBERT embeddings for unique permissions...")
        embeddings = self.sbert_model.encode(unique_perms, show_progress_bar=True, convert_to_tensor=True)

        print("  -> Clustering permissions based on semantic similarity...")
        clusters = util.community_detection(embeddings,
                                            min_community_size=2,
                                            threshold=self.config.DEDUPLICATION_THRESHOLD)
        print(f"  -> Found {len(clusters)} clusters of similar permissions.")

        canonical_list = []
        clustered_indices = set()

        # From each cluster, pick a representative (the shortest one)
        for cluster in clusters:
            clustered_indices.update(cluster)
            cluster_perms = [unique_perms[i] for i in cluster]
            canonical_perm = min(cluster_perms, key=len)
            canonical_list.append(canonical_perm)

        # Add all non-clustered (unique "outlier") permissions
        for i in range(len(unique_perms)):
            if i not in clustered_indices:
                canonical_list.append(unique_perms[i])

        print(f"  -> Final canonical namespace size: {len(canonical_list)} permissions.")

        # Save the canonical list to its CSV file
        df = pd.DataFrame(canonical_list, columns=["Permission Description"])
        df.to_csv(self.config.CANONICAL_NAMESPACE_FILE, index=False)
        print(f"  -> Phase 2 Complete. Canonical namespace saved to '{self.config.CANONICAL_NAMESPACE_FILE}'.")

    def _standardize_roles(self):
        """
        Phase 3: Standardize all draft permissions against the canonical namespace.
        Reads from DRAFT_PERMISSIONS_DIR and CANONICAL_NAMESPACE_FILE.
        Saves the final map to FINAL_ROLE_PERMISSION_MAP_FILE.
        """
        print("\n--- Phase 3: Standardizing all draft permissions ---")

        # 1. Load the canonical "dictionary" and embed it
        try:
            df = pd.read_csv(self.config.CANONICAL_NAMESPACE_FILE)
            df.columns = df.columns.str.strip()
            namespace_list = df["Permission Description"].dropna().tolist()
            if not namespace_list:
                print("!! ERROR: Canonical namespace is empty. Cannot standardize.")
                return

            print(f"  -> Loaded {len(namespace_list)} canonical permissions.")
            print("  -> Generating embeddings for namespace...")
            namespace_embeddings = self.sbert_model.encode(namespace_list, show_progress_bar=True)
        except Exception as e:
            print(
                f"!! ERROR: Failed to load or embed canonical namespace '{self.config.CANONICAL_NAMESPACE_FILE}': {e}")
            return

        # 2. Iterate through the "draft" files
        final_role_permission_map = {}
        draft_files = [f for f in os.listdir(self.config.DRAFT_PERMISSIONS_DIR) if f.endswith(".txt")]

        if not draft_files:
            print(
                f"!! WARNING: No draft .txt files found in '{self.config.DRAFT_PERMISSIONS_DIR}'. Cannot standardize.")
            return

        print(f"  -> Processing {len(draft_files)} draft files...")

        for filename in draft_files:
            role_name = os.path.splitext(filename)[0]
            role_file_path = os.path.join(self.config.DRAFT_PERMISSIONS_DIR, filename)

            with open(role_file_path, 'r', encoding='utf-8') as f:
                draft_permissions = [line.strip() for line in f if line.strip()]

            if not draft_permissions:
                final_role_permission_map[role_name] = []
                continue

            # 3. Embed this role's draft permissions
            draft_embeddings = self.sbert_model.encode(draft_permissions)

            standardized_permissions = []
            # 4. Find the best match for each draft permission
            for draft_embedding in draft_embeddings:
                # Find the single best match from the canonical list
                sims = cosine_similarity([draft_embedding], namespace_embeddings)[0]
                best_match_index = np.argmax(sims)
                canonical_match = namespace_list[best_match_index]
                standardized_permissions.append(canonical_match)

            # 5. De-duplicate the final list for this role
            final_permission_set = sorted(list(set(standardized_permissions)))
            final_role_permission_map[role_name] = final_permission_set

        # 6. Save the final, clean, and consistent Role-Permission mapping
        with open(self.config.FINAL_ROLE_PERMISSION_MAP_FILE, 'w', encoding='utf-8') as f:
            json.dump(final_role_permission_map, f, indent=4)

        print(f"  -> Phase 3 Complete. Standardized map saved for {len(final_role_permission_map)} roles.")