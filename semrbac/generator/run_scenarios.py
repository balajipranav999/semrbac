"""
================================================================================
run_scenarios.py  -  every RBAC Role Permission Generator scenario (role-permission), generated
and validated with the same code as main.py and the web UI.

    python semrbac/generator/run_scenarios.py                     # all 115 roles
    python semrbac/generator/run_scenarios.py --model llama3.1:8b --out outputs/generator/scenarios
    python semrbac/generator/run_scenarios.py --only rag-few-shot__per-role-gt
    python semrbac/generator/run_scenarios.py --platform aws --out outputs/generator/aws_scenarios
    python semrbac/generator/run_scenarios.py --platform aws-large --out outputs/generator/aws_scenarios_80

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

from config import OUTPUT_DIR, REPO_ROOT, STRATEGIES, Config  # noqa: E402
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

AWS_DIR = os.path.join(REPO_ROOT, "data", "aws")
AWS_KB_DIR = os.path.join(AWS_DIR, "knowledge_base")
# Settings per platform. AWS: the 20 managed policies of data/aws. Few-shot examples come from the same file
# (the policy being generated is never its own example). The knowledge base is the whole AWS action
# catalogue of the Service Authorization Reference (fetch_aws_actions.py; no policy data). Its entries are
# embedded with their service prefix ("dynamodb: Grants permission to ...") and searched with the policy
# name + description, because many AWS descriptions do not name their service and the catalogue spans
# 476 services.
#   aws   counts sized for AWS. A policy holds 188.5 permissions on average (6 to 1,145) against 13.9
#         for an Azure role, so with Azure's counts recall cannot pass 0.17 (fixed 10) or 0.29 (range up
#         to 20). Here: fixed 50, range 40-60, per-role-gt the real count up to 60 (recall ceilings 0.52 /
#         0.58 / 0.58), RAG shows 60 entries, and the namespace merges at cosine >= 0.95: AWS actions of
#         one service differ only in their object ("describe a table" / "describe a backup"), and at 0.85
#         the real policies themselves would lose a third of their actions (3,769 -> 2,492; at 0.95
#         3,510). LLM_MAX_TOKENS 3072 (60 lines need about 1,200) stops runaway answers.
AWS_FILES = {"PLATFORM_NAME": "AWS IAM",
             "ROLES_FILE": os.path.join(AWS_DIR, "AWS_Role_Descriptions.csv"),
             "EXAMPLES_FILE": os.path.join(AWS_DIR, "AWS_Permission_Assignment.csv"),
             "GROUND_TRUTH_FILE": os.path.join(AWS_DIR, "AWS_Permission_Assignment.csv"),
             "COUNTS_FILE": os.path.join(AWS_DIR, "AWS_Role_Permission_Counts.csv"),
             "KB_SOURCE_FILE": os.path.join(AWS_KB_DIR, "aws_service_actions.csv"),
             "KB_CONTEXT_COLUMN": "service",
             "KNOWLEDGE_BASE_CHUNKS": os.path.join(AWS_KB_DIR, "aws_actions_chunks.json"),
             "KNOWLEDGE_BASE_EMBEDDINGS": os.path.join(AWS_KB_DIR, "aws_actions_embeddings.npy"),
             "RAG_QUERY": "name+description"}
PLATFORMS = {
    "azure": {},
    "aws": {**AWS_FILES, "PERMISSION_COUNT": 50, "PERMISSION_COUNT_MIN": 40, "PERMISSION_COUNT_MAX": 60,
            "PERMISSION_COUNT_CAP": 60, "RAG_TOP_K": 60, "DEDUPLICATION_THRESHOLD": 0.95,
            "LLM_MAX_TOKENS": 3072},
}
# aws-large: the AWS setting with a larger count (range 60-80, cap 80) and as many RAG entries; best setting only.
PLATFORMS["aws-large"] = {**PLATFORMS["aws"], "PERMISSION_COUNT": 70, "PERMISSION_COUNT_MIN": 60,
                          "PERMISSION_COUNT_MAX": 80, "PERMISSION_COUNT_CAP": 80, "RAG_TOP_K": 80,
                          "LLM_MAX_TOKENS": 4096}
AWS_STRATEGIES = ("rag-few-shot" + SIMILAR, "zero-shot", "rag", "few-shot" + SIMILAR, "rag-few-shot", "few-shot")
# aws: strategy by strategy (best, then the zero-shot baseline), each under the three count rules, so a
# partial run already compares the main settings.
PLATFORM_SCENARIOS = {
    "aws": [f"{s}__{c}" for s in AWS_STRATEGIES for c in ("range", "per-role-gt", "fixed")],
    "aws-large": ["rag-few-shot" + SIMILAR + "__range"],
}


def scenarios():
    """Ordered so the setting of the original study (per-role counts) comes first."""
    return [f"{s}__{c}" for c in COUNT_RULES for s in SCENARIO_STRATEGIES]


def make_config(name, out_root, num_roles, model, seed=None, platform="azure"):
    cfg = Config()
    for key, value in PLATFORMS[platform].items():
        setattr(cfg, key, value)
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
        s = r["summary_metrics"]
        strategy, rule = name.split("__")
        rows.append({"scenario": name, "strategy": strategy, "count_rule": rule, "roles": s["roles_compared"],
                     "precision": round(s["avg_precision"], 4), "recall": round(s["avg_recall"], 4),
                     "f1": round(s.get("avg_f1", float("nan")), 4)})
    table = pd.DataFrame(rows)
    if table.empty:
        return table
    table.to_csv(os.path.join(out_root, "summary.csv"), index=False)
    with open(os.path.join(out_root, "summary.md"), "w", encoding="utf-8") as f:
        f.write("| Strategy | Count rule | Roles | Precision (= alignment) | Recall | F1 |\n|---|---|---|---|---|---|\n")
        for r in rows:
            f.write(f"| {r['strategy']} | {r['count_rule']} | {r['roles']} | {r['precision']:.4f} | "
                    f"{r['recall']:.4f} | {r['f1']:.4f} |\n")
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
    parser.add_argument("--platform", choices=list(PLATFORMS), default="azure",
                        help="data set (aws: AWS-sized counts, 6 strategies x range, per-role-gt and fixed; "
                             "aws-large: range 60-80, rag-few-shot-similar only)")
    args = parser.parse_args()

    out_root = os.path.abspath(args.out)
    os.makedirs(out_root, exist_ok=True)
    sbert = load_sbert(Config())
    default = PLATFORM_SCENARIOS.get(args.platform) or scenarios()
    for name in args.only or default:
        cfg = make_config(name, out_root, args.roles, args.model, args.seed, args.platform)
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
