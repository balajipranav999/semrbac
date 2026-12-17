"""
================================================================================
pipeline_validation.py  -  PA validation (the only step that reads the ground truth)

Compares a generated role map (JSON {role: [permissions]}) with the real
role-permission file (GROUND_TRUTH_FILE). Works for the LLM output or any role
map you bring.

  1. Keep the roles present in both files.
  2. Per role: embed both permission lists with Sentence-BERT, compare every
     pair by cosine similarity, and pick the one-to-one pairing with the highest
     total similarity (Hungarian method). With S = summed similarity of the pairs:
       precision = alignment score = S / matched pairs   (mean similarity of the pairs)
       recall    = S / real (ground-truth) permissions
       F1        = harmonic mean of precision and recall (per role; the summary
                   avg_f1 is the harmonic mean of avg_precision and avg_recall)
     A real permission left without a partner adds 0 to S, so missing
     permissions lower recall.
  3. Only precision, recall and F1 are reported. For reference only, the JSON
     also keeps match scores (pairs with similarity >= MATCH_THRESHOLD), and over
     all roles keyword Jaccard, Jensen-Shannon divergence and permission reuse.
================================================================================
"""

import json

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
        summary = {"roles_compared": len(common), "roles_without_ground_truth": len(missing),
                   **summarise(table, self.config.MATCH_THRESHOLD)}
        results = {"method": self.label,
                   "generated_file": self.generated_file,
                   "ground_truth_file": self.config.GROUND_TRUTH_FILE,
                   "summary_metrics": summary,
                   "advanced_metrics": self.corpus_metrics(common),
                   "detailed_results_by_role": detailed}
        save_json(self.results_file, results)
        self.log(f"  -> precision {summary['avg_precision']:.4f}, "
                 f"recall {summary['avg_recall']:.4f}, F1 {summary['avg_f1']:.4f} over {len(common)} roles; "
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
        return {
            "metrics": self.pair_metrics(sim[rows, cols], len(predicted), len(real), self.config.MATCH_THRESHOLD),
            "matched_pairs": pairs,
            "unmatched_predictions": [p for i, p in enumerate(predicted) if i not in matched_rows],
            "unmatched_ground_truth": [p for i, p in enumerate(real) if i not in matched_cols],
        }

    @staticmethod
    def pair_metrics(similarities, n_predicted, n_real, threshold):
        """Scores of one role from the similarities of its matched pairs (see the module docstring)."""
        sims = np.asarray(similarities, dtype=float)
        total = float(sims.sum())                          # S: total similarity of the matched pairs
        precision = total / len(sims) if len(sims) else 0.0   # = alignment score
        recall = total / n_real if n_real else 0.0
        good = int((sims >= threshold).sum())
        match_p = good / n_predicted if n_predicted else 0.0
        match_r = good / n_real if n_real else 0.0
        return {"alignment_score": precision,
                "precision": precision,
                "recall": recall,
                "f1": 2 * precision * recall / (precision + recall) if precision + recall > 0 else 0.0,
                "match_precision": match_p,
                "match_recall": match_r,
                "match_f1": 2 * match_p * match_r / (match_p + match_r) if good else 0.0}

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


def summarise(table, threshold):
    """Averages over the roles of a per-role metrics table. avg_f1 is the harmonic mean of avg_precision
    and avg_recall (so it always lies between them); mean_role_f1 is the mean of the per-role F1."""
    mean = lambda col: float(pd.to_numeric(table[col]).mean())   # noqa: E731
    p, r = mean("precision"), mean("recall")
    return {"avg_alignment_score": mean("alignment_score"),
            "avg_precision": p,
            "avg_recall": r,
            "avg_f1": 2 * p * r / (p + r) if p + r > 0 else 0.0,
            "mean_role_f1": mean("f1"),
            "match_threshold": threshold,
            "avg_match_precision": mean("match_precision"),
            "avg_match_recall": mean("match_recall"),
            "avg_match_f1": mean("match_f1"),
            "avg_predicted_count": mean("Predicted Count"),
            "avg_ground_truth_count": mean("Ground Truth Count")}


def rescore_results(path, threshold=None):
    """Recomputes the per-role and summary scores of a saved results file from its matched pairs, without
    embedding anything again (the pairs and their similarities do not change). Overwrites the file;
    -> the new summary."""
    with open(path, encoding="utf-8") as f:
        results = json.load(f)
    summary = results["summary_metrics"]
    threshold = summary.get("match_threshold", 0.7) if threshold is None else threshold
    for d in results["detailed_results_by_role"].values():
        d.update(ValidationPipeline.pair_metrics([p["similarity"] for p in d["Matched Pairs"]],
                                                 d["Predicted Count"], d["Ground Truth Count"], threshold))
    table = pd.DataFrame(results["detailed_results_by_role"]).T
    summary.update(summarise(table, threshold))
    save_json(path, results)
    return summary


if __name__ == "__main__":
    # python pipeline_validation.py <results.json or folder> ...  -> rescores every validation_results*.json
    import glob
    import os
    import sys

    for target in sys.argv[1:]:
        files = (glob.glob(os.path.join(target, "**", "validation_results*.json"), recursive=True)
                 if os.path.isdir(target) else [target])
        for file in sorted(files):
            s = rescore_results(file)
            print(f"{file}: precision {s['avg_precision']:.4f}  "
                  f"recall {s['avg_recall']:.4f}  F1 {s['avg_f1']:.4f}")

