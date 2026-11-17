"""
================================================================================
pipeline_validation.py

Contains the ValidationPipeline class. This pipeline runs *after* the
NamespacePipeline. Its job is to validate the final, standardized
permission map against the ground truth.

1.  Loads the ground truth role map.
2.  Loads the final generated (standardized) role map.
3.  Filters for roles common to both datasets.
4.  Performs 1-to-1 semantic validation (Hungarian algorithm) for each role.
5.  Calculates advanced statistical metrics (JSD, Jaccard, Reuse) on the
    *entire dataset*.
6.  Saves all results to the validation JSON file.
================================================================================
"""

import pandas as pd
import numpy as np
import json
from scipy.optimize import linear_sum_assignment
from sentence_transformers import util
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from scipy.spatial.distance import jensenshannon

# Import the data loading utilities
from utils_data import load_ground_truth_roles, load_generated_roles


class ValidationPipeline:
    """
    Runs the end-to-end validation process on the *final standardized output*.
    """

    def __init__(self, config, sbert_model):
        self.config = config
        self.sbert_model = sbert_model
        self.ground_truth_roles = {}
        self.generated_roles = {}
        self.common_roles = {}  # Filtered map of {role: {gt: [], gen: []}}
        self.detailed_results = {}
        self.summary_metrics = {}
        self.advanced_metrics = {}
        print("ValidationPipeline initialized.")

    def run(self):
        """Executes the full validation pipeline."""
        print(f"\n=== STARTING VALIDATION PIPELINE ===")

        # 1. Load both datasets
        self.ground_truth_roles = load_ground_truth_roles(
            self.config.ROLES_DESCRIPTION_FILE,
            self.config.PERMISSION_ASSIGNMENT_FILE
        )
        self.generated_roles = load_generated_roles(
            self.config.FINAL_ROLE_PERMISSION_MAP_FILE
        )

        if not self.ground_truth_roles or not self.generated_roles:
            print("!! ERROR: Could not load ground truth or generated roles. Aborting validation.")
            return None

        # 2. Filter to common roles
        self._filter_common_roles()
        if not self.common_roles:
            print("!! ERROR: No roles are common to both ground truth and generated files. Aborting.")
            return None

        print(f"  -> Found {len(self.common_roles)} roles common to both datasets for validation.")

        # 3. Run detailed 1-to-1 validation for each common role
        for role_name, data in self.common_roles.items():
            print(f"  -> Validating role: {role_name}")
            role_results = self._validate_role_one_to_one(
                data['gen'],
                data['gt']
            )
            self.detailed_results[role_name] = {
                **role_results['metrics'],
                "Predicted Count": len(data['gen']),
                "Ground Truth Count": len(data['gt']),
                "Matched Pairs": role_results['matched_pairs'],
                "Unmatched Predictions": role_results['unmatched_predictions'],
                "Unmatched Ground Truth": role_results['unmatched_ground_truth']
            }

        # 4. Calculate and print summary metrics (Averages)
        self._calculate_summary_metrics()

        # 5. Calculate advanced statistical metrics (JSD, Jaccard, Reuse)
        self.advanced_metrics = self._calculate_advanced_metrics()

        # 6. Save all results to a single JSON
        final_output = {
            "summary_metrics": self.summary_metrics,
            "advanced_metrics": self.advanced_metrics,
            "detailed_results_by_role": self.detailed_results
        }

        with open(self.config.VALIDATION_RESULTS_JSON, 'w') as f:
            json.dump(final_output, f, indent=4)
        print(f"\n✅ Detailed validation and metrics saved to '{self.config.VALIDATION_RESULTS_JSON}'")

        print(f"\n=== VALIDATION PIPELINE COMPLETE ===")
        return final_output

    def _filter_common_roles(self):
        """Finds intersection of roles and prepares a common data map."""
        common_role_names = set(self.ground_truth_roles.keys()) & set(self.generated_roles.keys())

        self.common_roles = {}
        for name in common_role_names:
            gt_perms = self.ground_truth_roles[name]['permissions']
            gen_perms = self.generated_roles[name]

            # Ensure lists are clean and contain only strings
            gt_perms_clean = [str(p) for p in gt_perms if p and pd.notna(p)]
            gen_perms_clean = [str(p) for p in gen_perms if p and pd.notna(p)]

            if gt_perms_clean and gen_perms_clean:
                self.common_roles[name] = {
                    "gt": gt_perms_clean,
                    "gen": gen_perms_clean
                }

    def _validate_role_one_to_one(self, predicted_perms, ground_truth_perms):
        """Compares permissions using Optimal Assignment (Hungarian algorithm)."""
        # Note: predicted_perms and ground_truth_perms are already filtered, non-empty lists

        gt_embeddings = self.sbert_model.encode(ground_truth_perms, convert_to_tensor=True)
        pred_embeddings = self.sbert_model.encode(predicted_perms, convert_to_tensor=True)

        similarity_matrix = util.pytorch_cos_sim(pred_embeddings, gt_embeddings).cpu().numpy()

        # We want to MAXIMIZE similarity, but linear_sum_assignment MINIMIZES cost.
        # So, cost = 1 - similarity.
        cost_matrix = 1 - similarity_matrix

        row_ind, col_ind = linear_sum_assignment(cost_matrix)

        num_pairs_found = len(row_ind)
        matched_similarities = similarity_matrix[row_ind, col_ind]

        # Alignment score is the average similarity of the optimal matches
        alignment_score = float(matched_similarities.mean()) if num_pairs_found > 0 else 0.0

        # Precision = (Matched Pairs) / (Total Predicted)
        precision = float(num_pairs_found / len(predicted_perms))

        # Recall = (Matched Pairs) / (Total Ground Truth)
        recall = float(num_pairs_found / len(ground_truth_perms))

        matched_pairs = []
        unmatched_pred_indices = set(range(len(predicted_perms))) - set(row_ind)
        unmatched_gt_indices = set(range(len(ground_truth_perms))) - set(col_ind)

        for r, c in zip(row_ind, col_ind):
            matched_pairs.append({
                "predicted": predicted_perms[r],
                "ground_truth": ground_truth_perms[c],
                "similarity": float(similarity_matrix[r, c])
            })

        unmatched_predictions = [predicted_perms[i] for i in unmatched_pred_indices]
        unmatched_ground_truth = [ground_truth_perms[i] for i in unmatched_gt_indices]

        return {
            "metrics": {"alignment_score": alignment_score, "precision": precision, "recall": recall},
            "matched_pairs": matched_pairs,
            "unmatched_predictions": unmatched_predictions,
            "unmatched_ground_truth": unmatched_ground_truth
        }

    def _calculate_summary_metrics(self):
        """Calculates and prints average metrics from the detailed results."""
        if not self.detailed_results:
            print("  -> No detailed results to summarize.")
            return

        summary_df = pd.DataFrame.from_records(
            [{"Role Name": role, **res} for role, res in self.detailed_results.items()]
        )

        self.summary_metrics = {
            "avg_alignment_score": summary_df['alignment_score'].mean(),
            "avg_precision": summary_df['precision'].mean(),
            "avg_recall": summary_df['recall'].mean()
        }

        print("\n--- Averages Across All Roles (Detailed) ---")
        print(f"Average Alignment Score: {self.summary_metrics['avg_alignment_score']:.4f}")
        print(f"Average Precision: {self.summary_metrics['avg_precision']:.2%}")
        print(f"Average Recall: {self.summary_metrics['avg_recall']:.2%}")

    def _calculate_advanced_metrics(self):
        """Calculates JSD, Jaccard, and Reuse metrics."""
        print("\n--- Calculating Advanced Metrics ---")

        # 1. Prepare flat lists of all permissions
        all_gt_permissions = [perm for role in self.common_roles.values() for perm in role['gt']]
        all_gen_permissions = [perm for role in self.common_roles.values() for perm in role['gen']]

        if not all_gt_permissions or not all_gen_permissions:
            print("!! ERROR: No valid permissions found. Skipping advanced metrics.")
            return {}

        # 2. Metric 1: Keyword Distribution (Jaccard)
        gt_keywords = self._get_top_n_keywords(all_gt_permissions)
        gen_keywords = self._get_top_n_keywords(all_gen_permissions)
        keyword_jaccard = self._calculate_jaccard_index(gt_keywords, gen_keywords)
        print(f"  -> Jaccard Index of Top Keywords: {keyword_jaccard:.4f}")

        # 3. Metric 2: Jensen-Shannon Divergence (JSD)
        jsd_score = self._calculate_js_divergence(all_gt_permissions, all_gen_permissions)
        print(f"  -> Jensen-Shannon Divergence: {jsd_score:.4f}")

        # 4. Metric 3: Permission Reuse Rate
        gt_reuse_map = {role: data['gt'] for role, data in self.common_roles.items()}
        gen_reuse_map = {role: data['gen'] for role, data in self.common_roles.items()}

        gt_reuse, gt_total, gt_unique = self._calculate_permission_reuse(gt_reuse_map)
        gen_reuse, gen_total, gen_unique = self._calculate_permission_reuse(gen_reuse_map)

        print("  Ground Truth:")
        print(f"    -> Total Assignments: {gt_total}")
        print(f"    -> Unique Permissions: {gt_unique}")
        print(f"    -> Reuse Rate: {gt_reuse:.4f}")
        print("  Generated Dataset:")
        print(f"    -> Total Assignments: {gen_total}")
        print(f"    -> Unique Permissions: {gen_unique}")
        print(f"    -> Reuse Rate: {gen_reuse:.4f}")

        return {
            "keyword_jaccard": keyword_jaccard,
            "js_divergence": jsd_score,
            "ground_truth_total_assignments": gt_total,
            "ground_truth_unique_permissions": gt_unique,
            "ground_truth_reuse": gt_reuse,
            "generated_total_assignments": gen_total,
            "generated_unique_permissions": gen_unique,
            "generated_reuse": gen_reuse
        }

    # --- Advanced Metrics Helper Functions ---

    def _get_top_n_keywords(self, permission_texts):
        """Extracts top N TF-IDF keywords from a list of permission texts."""
        vectorizer = TfidfVectorizer(
            stop_words=self.config.STOP_WORDS,
            max_features=self.config.TOP_N_KEYWORDS
        )
        vectorizer.fit(permission_texts)
        return set(vectorizer.get_feature_names_out())

    def _calculate_jaccard_index(self, set1, set2):
        """Calculates the Jaccard Index between two sets."""
        intersection = len(set1.intersection(set2))
        union = len(set1.union(set2))
        return intersection / union if union > 0 else 0

    def _calculate_js_divergence(self, texts1, texts2):
        """Calculates the Jensen-Shannon Divergence between word distributions."""
        try:
            all_texts = texts1 + texts2
            vectorizer = CountVectorizer(stop_words=self.config.STOP_WORDS)
            vectorizer.fit(all_texts)

            counts1 = vectorizer.transform(texts1).sum(axis=0)
            counts2 = vectorizer.transform(texts2).sum(axis=0)

            p = np.array(counts1).flatten() + 1e-10  # Epsilon for stability
            q = np.array(counts2).flatten() + 1e-10
            p = p / p.sum()
            q = q / q.sum()

            jsd = jensenshannon(p, q)
            return jsd ** 2  # Return divergence, not distance
        except Exception as e:
            print(f"  -> WARNING: Could not calculate JSD: {e}")
            return 0.0

    def _calculate_permission_reuse(self, role_permission_map):
        """Calculates the permission reuse rate."""
        all_assignments = []
        unique_permissions = set()

        for role, permissions in role_permission_map.items():
            all_assignments.extend(permissions)
            unique_permissions.update(permissions)

        total_assignments = len(all_assignments)
        num_unique_permissions = len(unique_permissions)

        if num_unique_permissions == 0:
            return 0, 0, 0  # Avoid division by zero

        reuse_rate = total_assignments / num_unique_permissions
        return reuse_rate, total_assignments, num_unique_permissions