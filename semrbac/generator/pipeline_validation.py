"""
================================================================================
pipeline_validation.py  -  validation pipeline (the only step that reads the ground truth)

Compares a generated role map (JSON {role: [permissions]}) with the real
role-permission file (GROUND_TRUTH_FILE). Works for the LLM output or any role
map you bring.

  1. Keep the roles present in both files.
  2. Per role: embed both permission lists with Sentence-BERT, compare every
     pair by cosine similarity, and pick the one-to-one pairing with the highest
     total similarity (Hungarian method).
       alignment score = mean similarity of the pairs
       precision       = pairs / generated permissions
       recall          = pairs / real permissions
     Precision and recall above only compare list lengths. The match scores
     count a pair only if its similarity is at least MATCH_THRESHOLD:
       match precision = good pairs / generated permissions
       match recall    = good pairs / real permissions
       match F1        = harmonic mean of the two (0 if no good pair)
  3. Over all roles: keyword Jaccard (top TF-IDF words), Jensen-Shannon
     divergence of the word distributions, and permission reuse
     (assignments / distinct permissions).
================================================================================
"""

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import jensenshannon
from sentence_transformers import util
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer, TfidfVectorizer

from utils_data import load_role_map, load_role_permissions, save_json

STOP_WORDS = sorted(ENGLISH_STOP_WORDS)


class ValidationPipeline:

    def __init__(self, config, sbert_model, generated_file, results_file, label="generated", log=print):
        self.config = config
        self.sbert_model = sbert_model
        self.generated_file = generated_file
        self.results_file = results_file
        self.label = label
        self.log = log

    def run(self, ground_truth=None):
        """-> results dict (also saved to results_file), or None if no role can be compared."""
        self.log(f"--- Validating '{self.label}' against {self.config.GROUND_TRUTH_FILE} ---")
        ground_truth = ground_truth or load_role_permissions(self.config.GROUND_TRUTH_FILE)
        generated = load_role_map(self.generated_file)

        common = {}
        for role, perms in generated.items():
            gen = [str(p) for p in perms if p and pd.notna(p)]
            real = ground_truth.get(role, [])
            if gen and real:
                common[role] = {"gen": gen, "gt": real}
        missing = sorted(set(generated) - set(ground_truth))
        if missing:
            self.log(f"  -> {len(missing)} generated roles have no ground truth and are skipped: {missing[:5]}")
        if not common:
            self.log("!! No role appears in both the generated map and the ground truth.")
            return None

        detailed = {}
        for role, data in common.items():
            res = self.match_role(data["gen"], data["gt"])
            detailed[role] = {**res["metrics"],
                              "Predicted Count": len(data["gen"]),
                              "Ground Truth Count": len(data["gt"]),
                              "Matched Pairs": res["matched_pairs"],
                              "Unmatched Predictions": res["unmatched_predictions"],
                              "Unmatched Ground Truth": res["unmatched_ground_truth"]}

        table = pd.DataFrame(detailed).T
        summary = {
            "roles_compared": len(common),
            "roles_without_ground_truth": len(missing),
            "avg_alignment_score": float(table["alignment_score"].mean()),
            "avg_precision": float(table["precision"].mean()),
            "avg_recall": float(table["recall"].mean()),
            "match_threshold": self.config.MATCH_THRESHOLD,
            "avg_match_precision": float(table["match_precision"].mean()),
            "avg_match_recall": float(table["match_recall"].mean()),
            "avg_match_f1": float(table["match_f1"].mean()),
            "avg_predicted_count": float(table["Predicted Count"].mean()),
            "avg_ground_truth_count": float(table["Ground Truth Count"].mean()),
        }
        results = {"method": self.label,
                   "generated_file": self.generated_file,
                   "ground_truth_file": self.config.GROUND_TRUTH_FILE,
                   "summary_metrics": summary,
                   "advanced_metrics": self.corpus_metrics(common),
                   "detailed_results_by_role": detailed}
        save_json(self.results_file, results)
        self.log(f"  -> alignment {summary['avg_alignment_score']:.4f}, precision {summary['avg_precision']:.2%}, "
                 f"recall {summary['avg_recall']:.2%}, match F1 {summary['avg_match_f1']:.4f} over {len(common)} roles; "
                 f"saved to {self.results_file}")
        return results

    # -------------------------------------------------------------------------

    def match_role(self, predicted, real):
        """One-to-one optimal matching (Hungarian method) on cosine similarity."""
        sim = util.pytorch_cos_sim(self.sbert_model.encode(predicted, convert_to_tensor=True),
                                   self.sbert_model.encode(real, convert_to_tensor=True)).cpu().numpy()
        rows, cols = linear_sum_assignment(1 - sim)
        pairs = [{"predicted": predicted[r], "ground_truth": real[c], "similarity": float(sim[r, c])}
                 for r, c in zip(rows, cols)]
        matched_rows, matched_cols = set(rows), set(cols)
        good = int((sim[rows, cols] >= self.config.MATCH_THRESHOLD).sum()) if len(rows) else 0
        match_p, match_r = good / len(predicted), good / len(real)
        return {
            "metrics": {"alignment_score": float(sim[rows, cols].mean()) if len(rows) else 0.0,
                        "precision": len(rows) / len(predicted),
                        "recall": len(rows) / len(real),
                        "match_precision": match_p,
                        "match_recall": match_r,
                        "match_f1": 2 * match_p * match_r / (match_p + match_r) if good else 0.0},
            "matched_pairs": pairs,
            "unmatched_predictions": [p for i, p in enumerate(predicted) if i not in matched_rows],
            "unmatched_ground_truth": [p for i, p in enumerate(real) if i not in matched_cols],
        }

    def corpus_metrics(self, common):
        real_all = [p for d in common.values() for p in d["gt"]]
        gen_all = [p for d in common.values() for p in d["gen"]]

        def keywords(texts):
            vec = TfidfVectorizer(stop_words=STOP_WORDS, max_features=self.config.TOP_N_KEYWORDS)
            vec.fit(texts)
            return set(vec.get_feature_names_out())

        k_real, k_gen = keywords(real_all), keywords(gen_all)
        keyword_jaccard = len(k_real & k_gen) / len(k_real | k_gen) if k_real | k_gen else 0.0

        counts = CountVectorizer(stop_words=STOP_WORDS).fit(real_all + gen_all)
        p = np.asarray(counts.transform(real_all).sum(axis=0)).ravel() + 1e-10
        q = np.asarray(counts.transform(gen_all).sum(axis=0)).ravel() + 1e-10
        js_divergence = float(jensenshannon(p / p.sum(), q / q.sum()) ** 2)

        def reuse(key):
            total = sum(len(d[key]) for d in common.values())
            unique = len({x for d in common.values() for x in d[key]})
            return (total / unique if unique else 0.0), total, unique

        gt_reuse, gt_total, gt_unique = reuse("gt")
        gen_reuse, gen_total, gen_unique = reuse("gen")
        return {"keyword_jaccard": keyword_jaccard, "js_divergence": js_divergence,
                "ground_truth_total_assignments": gt_total, "ground_truth_unique_permissions": gt_unique,
                "ground_truth_reuse": gt_reuse,
                "generated_total_assignments": gen_total, "generated_unique_permissions": gen_unique,
                "generated_reuse": gen_reuse}
