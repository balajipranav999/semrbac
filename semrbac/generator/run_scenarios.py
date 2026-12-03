"""
================================================================================
run_scenarios.py  -  every RBAC Role Permission Generator scenario (role-permission), generated
and validated with the same code as main.py and the web UI.

    python semrbac/generator/run_scenarios.py                     # all 115 roles
    python semrbac/generator/run_scenarios.py --model llama3.1:8b --out outputs/generator/scenarios
    python semrbac/generator/run_scenarios.py --only rag-few-shot__per-role-gt

Scenarios = the prompting strategies x 4 count rules:

    strategies   zero-shot, few-shot, rag, rag-few-shot, and few-shot-similar, rag-few-shot-similar
                 (the same, with the example roles chosen by similarity of their descriptions to the
                 role being generated instead of at random: FEW_SHOT_SELECTION "similar")
    count rules  per-role-gt  exactly the real number of each role (counts only, as in the original study)
                 range        between PERMISSION_COUNT_MIN and PERMISSION_COUNT_MAX
                 auto         the model decides, at most PERMISSION_COUNT_MAX
                 fixed        exactly PERMISSION_COUNT for every role

All other settings are the defaults in config.py. Each scenario gets its own folder
(drafts and prompts, namespace, role map, generation_settings.json, validation JSON
and PDF report); summary.csv and summary.md compare them. A scenario whose
validation file already exists is skipped, so an interrupted run can be resumed.
================================================================================
"""

import argparse
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import OUTPUT_DIR, STRATEGIES, Config  # noqa: E402
from main import load_sbert, run_generation, run_validation  # noqa: E402
from utils_data import load_role_descriptions  # noqa: E402

COUNT_RULES = {
    "per-role-gt": {"PERMISSION_COUNT_MODE": "per-role", "PERMISSION_COUNT_SOURCE": "ground-truth"},
    "range": {"PERMISSION_COUNT_MODE": "range"},
    "auto": {"PERMISSION_COUNT_MODE": "auto"},
    "fixed": {"PERMISSION_COUNT_MODE": "fixed"},
}
SIMILAR = "-similar"          # strategy suffix: example roles chosen by similarity
NOSEED = "-noseed"            # strategy suffix: example roles drawn at random without a seed
SCENARIO_STRATEGIES = (list(STRATEGIES) + [s + SIMILAR for s in STRATEGIES if "few-shot" in s]
                       + [s + NOSEED for s in STRATEGIES if "few-shot" in s])


def scenarios():
    """Ordered so the setting of the original study (per-role counts) comes first."""
    return [f"{s}__{c}" for c in COUNT_RULES for s in SCENARIO_STRATEGIES]


def make_config(name, out_root, num_roles, model, seed=None):
    cfg = Config()
    cfg.OUTPUT_DIR = os.path.join(out_root, name)
    cfg.NUM_ROLES = num_roles
    cfg.LLM_MODEL_NAME = model
    cfg.RESUME_DRAFTS = True                               # an interrupted scenario continues where it stopped
    if seed is not None:
        cfg.RANDOM_SEED = seed
    strategy, rule = name.split("__")
    if strategy.endswith(SIMILAR):
        strategy = strategy[:-len(SIMILAR)]
        cfg.FEW_SHOT_SELECTION = "similar"
    elif strategy.endswith(NOSEED):
        strategy = strategy[:-len(NOSEED)]
        cfg.FEW_SHOT_SELECTION = "random-unseeded"
    cfg.GENERATION_STRATEGY = strategy
    for key, value in COUNT_RULES[rule].items():
        setattr(cfg, key, value)
    return cfg


def summary(out_root):
    rows = []
    for name in scenarios():
        folder = os.path.join(out_root, name)
        files = [f for f in os.listdir(folder) if f.startswith("validation_results_")] if os.path.isdir(folder) else []
        if not files:
            continue
        with open(os.path.join(folder, files[0]), encoding="utf-8") as f:
            r = json.load(f)
        s, a = r["summary_metrics"], r["advanced_metrics"]
        strategy, rule = name.split("__")
        rows.append({"scenario": name, "strategy": strategy, "count_rule": rule,
                     "roles": s["roles_compared"], "alignment": round(s["avg_alignment_score"], 4),
                     "precision": round(s["avg_precision"], 4), "recall": round(s["avg_recall"], 4),
                     "match_f1": round(s.get("avg_match_f1", float("nan")), 4),
                     "generated_per_role": round(s["avg_predicted_count"], 2),
                     "real_per_role": round(s["avg_ground_truth_count"], 2),
                     "keyword_jaccard": round(a["keyword_jaccard"], 4), "js_divergence": round(a["js_divergence"], 4)})
    table = pd.DataFrame(rows)
    if table.empty:
        return table
    table.to_csv(os.path.join(out_root, "summary.csv"), index=False)
    with open(os.path.join(out_root, "summary.md"), "w", encoding="utf-8") as f:
        f.write("| Strategy | Count rule | Roles | Alignment | Match F1 | Precision | Recall | Generated / real per role "
                "| Keyword Jaccard | JS divergence |\n|---|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            f.write(f"| {r['strategy']} | {r['count_rule']} | {r['roles']} | {r['alignment']:.4f} | {r['match_f1']:.4f} | "
                    f"{r['precision']:.1%} | {r['recall']:.1%} | {r['generated_per_role']} / {r['real_per_role']} | "
                    f"{r['keyword_jaccard']:.4f} | {r['js_divergence']:.4f} |\n")
    return table


def main():
    parser = argparse.ArgumentParser(description="Generate and validate every scenario")
    parser.add_argument("--roles", type=int, default=0, help="first N roles of the roles file (0 = all)")
    parser.add_argument("--model", default=Config().LLM_MODEL_NAME)
    parser.add_argument("--out", default=os.path.join(OUTPUT_DIR, "scenarios"))
    parser.add_argument("--only", nargs="+", choices=scenarios(), help="run only these scenarios")
    parser.add_argument("--no-report", action="store_true", help="skip the PDF reports")
    parser.add_argument("--seed", type=int, default=None,
                        help="RANDOM_SEED (example roles and the Ollama seed); default from config.py (42)")
    parser.add_argument("--revalidate", action="store_true",
                        help="validate the saved role maps of finished scenarios again (no LLM call), "
                             "e.g. after the validation measures changed")
    args = parser.parse_args()

    out_root = os.path.abspath(args.out)
    os.makedirs(out_root, exist_ok=True)
    sbert = load_sbert(Config())
    for name in args.only or scenarios():
        cfg = make_config(name, out_root, args.roles, args.model, args.seed)
        done = os.path.isdir(cfg.OUTPUT_DIR) and any(
            f.startswith("validation_results_") for f in os.listdir(cfg.OUTPUT_DIR))
        if done and args.revalidate and os.path.exists(cfg.FINAL_ROLE_PERMISSION_MAP_FILE):
            print(f"=== {name}: validating the saved role map again")
            run_validation(cfg, sbert, with_report=not args.no_report, log=print)
            continue
        if done:
            print(f"=== {name}: already done, skipped")
            continue
        print(f"\n=== {name} ===")
        start = time.perf_counter()
        roles = load_role_descriptions(cfg.ROLES_FILE)
        roles = dict(list(roles.items())[:cfg.NUM_ROLES or None])
        run_generation(cfg, sbert, roles, log=print,
                       progress=lambda i, n, role: print(f"  [{i}/{n}] {role}", flush=True))
        run_validation(cfg, sbert, with_report=not args.no_report, log=print)
        print(f"=== {name}: {time.perf_counter() - start:.0f} s")
        summary(out_root)

    table = summary(out_root)
    if not table.empty:
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print("\n" + table.drop(columns=["scenario"]).to_string(index=False))
    print(f"\nResults: {out_root}")


if __name__ == "__main__":
    main()
