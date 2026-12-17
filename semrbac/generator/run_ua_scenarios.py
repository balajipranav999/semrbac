"""
================================================================================
run_ua_scenarios.py  -  every UA generator scenario (user-role): role map x UA
method, on the role maps of run_scenarios.py and on the real permissions of the
same roles.

    python semrbac/generator/run_ua_scenarios.py --scenarios outputs/generator/scenarios
    python semrbac/generator/run_ua_scenarios.py --scenarios outputs/generator/scenarios --methods random cluster-spread
    python semrbac/generator/run_ua_scenarios.py --scenarios data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b --out outputs/generator/scenarios_ua --no-llm

Role maps   every <scenario>/final_role_permission_map.json under --scenarios,
            plus "ground-truth": the real permissions (GROUND_TRUTH_FILE) of the
            same roles, as a reference for the effect of the generated wording.
UA methods  random            uniform draw, ignoring meaning (baseline)
            cluster-spread    role groups, a user's roles from different groups (prototype)
            cluster-cohesive  role groups, a user's roles from one group first
            llm               the language model assigns the roles
Users       --users, default: as many real users as hold one of the roles in
            UA_REFERENCE_FILE (671 for the 115 Azure roles); MIN_ROLES_PER_USER /
            MAX_ROLES_PER_USER from config.py.
Seeds       the random methods run once per --seeds value and are averaged; llm
            runs once (the first seed).
Mining      the semantic role miner (modified metric, Sentence-BERT, K = 5,
            delta = 0.1, Standard) runs on the synthetic users of the first seed,
            and its roles are scored against the planted roles, with the same
            code as the miner (semrbac.evaluate). --no-mine skips it.

Every run is compared with UA_REFERENCE_FILE by distributions: roles per user, users
per role and co-assigned role pairs (see compare_with_reference in pipeline_assignment.py).
Each run gets a folder <out>/<role map>/<method>/seed_<n>/ with the files of the
assignment pipeline and run.json; summary_runs.csv has one row per finished run
in <out> (from every invocation), summary.csv / summary.md the means over the
seeds. Finished runs are skipped, so an interrupted run resumes.
================================================================================
"""

import argparse
import contextlib
import io
import json
import os
import sys
import time

import numpy as np
import pandas as pd

GENERATOR_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, GENERATOR_DIR)
sys.path.insert(0, os.path.abspath(os.path.join(GENERATOR_DIR, "..", "..")))   # for semrbac.miner

from config import OUTPUT_DIR, Config  # noqa: E402
from main import load_sbert, run_assignment  # noqa: E402
from utils_data import load_role_map, load_role_permissions, load_user_assignments, save_json  # noqa: E402

METHODS = {
    "random": {"UA_METHOD": "random"},
    "cluster-spread": {"UA_METHOD": "cluster", "UA_CLUSTER_MODE": "spread"},
    "cluster-cohesive": {"UA_METHOD": "cluster", "UA_CLUSTER_MODE": "cohesive"},
    "llm": {"UA_METHOD": "llm"},
}
GROUND_TRUTH = "ground-truth"


def role_maps(scenarios_dir, ground_truth_file):
    """-> {name: {role: [permissions]}}: every generated role map, then the real permissions of their roles."""
    maps = {}
    if scenarios_dir and os.path.isdir(scenarios_dir):
        for name in sorted(os.listdir(scenarios_dir)):
            path = os.path.join(scenarios_dir, name, "final_role_permission_map.json")
            if os.path.exists(path):
                maps[name] = load_role_map(path)
    if not maps:
        raise FileNotFoundError(f"No */final_role_permission_map.json under {scenarios_dir}; "
                                "run run_scenarios.py first.")
    roles = list(dict.fromkeys(r for m in maps.values() for r in m))
    real = load_role_permissions(ground_truth_file)
    maps[GROUND_TRUTH] = {r: real[r] for r in roles if r in real}
    return maps


def mine(cfg, sbert_cache):
    """Semantic role miner on the synthetic users; its roles are scored against the planted roles."""
    from semrbac.evaluate.report import evaluate_roles, summary_row
    from semrbac.miner import embeddings, metric_module
    from semrbac.miner.common import load_data

    embeddings.use("sbert")
    with contextlib.redirect_stdout(io.StringIO()):
        perm_assign_df, PD, UPA = load_data(cfg.PERMISSION_ASSIGNMENT_FILE, cfg.USER_ASSIGNMENT_FILE)
        key = tuple(sorted(PD["Permission"]))
        if key not in sbert_cache:
            sbert_cache.clear()
            sbert_cache[key] = embeddings.generate_permission_vectors(PD)
        vectors = sbert_cache[key]
        start = time.perf_counter()
        roles = metric_module("modified").semantic_role_miner(UPA, PD, num_clusters=min(5, len(PD)), deltal=0.1)
        seconds = round(time.perf_counter() - start, 2)
        numbers, _, _ = evaluate_roles(UPA, perm_assign_df, roles, vectors, name="Mined from synthetic UA")
    return {**summary_row(numbers), "planted_roles": int(perm_assign_df["Role"].nunique()), "seconds": seconds}


def run_row(name, method, seed, result, mining):
    s, c = result["stats"], result["comparison"] or {}
    row = {"role_map": name, "method": method, "seed": seed, "users": s["users"], "roles": s["roles"],
           "role_groups": len(set(result["clusters"].values())), "roles_per_user": s["avg_roles_per_user"],
           "roles_without_users": len(s["roles_without_users"]), "shared_roles": c.get("shared_roles"),
           "roles_per_user_distance": c.get("roles_per_user_distance"),
           "role_popularity_spearman": c.get("role_popularity_spearman"),
           "role_distribution_distance": c.get("role_distribution_distance"),
           "co_assigned_pairs_jaccard": c.get("co_assigned_pairs_jaccard"),
           "unknown_role_names": (result["repairs"] or {}).get("unknown_role_names")}
    if mining:
        row.update({"mined_roles": mining["roles"], "mined_coverage_pct": mining["coverage_pct"],
                    "mined_jaccard": mining["jaccard_mean"], "mined_cohesion": mining["cohesion_mean"]})
    return row


def saved_rows(out_root):
    """-> the row of every finished run under out_root, so separate invocations
    (e.g. --no-llm, then --methods llm) end up in one summary."""
    rows = []
    for folder, _, files in os.walk(out_root):
        if "run.json" in files:
            with open(os.path.join(folder, "run.json"), encoding="utf-8") as f:
                rows.append(json.load(f)["row"])
    order = {m: i for i, m in enumerate(METHODS)}
    return sorted(rows, key=lambda r: (r["role_map"] == GROUND_TRUTH, r["role_map"],
                                       order.get(r["method"], len(order)), r["seed"]))


def summarise(out_root, rows=None):
    runs = pd.DataFrame(saved_rows(out_root) if rows is None else rows)
    if runs.empty:
        return runs
    runs.to_csv(os.path.join(out_root, "summary_runs.csv"), index=False)
    numeric = [c for c in runs.columns if c not in ("role_map", "method", "seed")]
    runs[numeric] = runs[numeric].apply(pd.to_numeric, errors="coerce")       # all-None columns stay numeric
    grouped = runs.groupby(["role_map", "method"], sort=False)
    table = grouped[numeric].mean().round(4)
    table.insert(0, "seeds", grouped.size())
    table = table.reset_index()
    table.to_csv(os.path.join(out_root, "summary.csv"), index=False)

    def fmt(v, f="{:.3f}"):
        return "n/a" if v is None or (isinstance(v, float) and np.isnan(v)) else f.format(v)

    mined = "mined_coverage_pct" in table
    measures = ("roles_per_user_distance", "role_popularity_spearman", "co_assigned_pairs_jaccard")
    for col in measures:
        if col not in table:
            table[col] = np.nan
    with open(os.path.join(out_root, "summary.md"), "w", encoding="utf-8") as f:
        f.write("| Role map | UA method | Seeds | Roles per user | Roles-per-user distance | Popularity Spearman"
                " | Co-assigned pairs Jaccard"
                + (" | Mined roles | Mined coverage | Mined Jaccard | Mined cohesion" if mined else "") + " |\n")
        f.write("|---" * (7 + 4 * mined) + "|\n")
        for _, r in table.iterrows():
            f.write(f"| {r['role_map']} | {r['method']} | {r['seeds']} | {fmt(r['roles_per_user'], '{:.2f}')} | "
                    + " | ".join(fmt(r[col]) for col in measures))
            if mined:
                f.write(f" | {fmt(r['mined_roles'], '{:.1f}')} | {fmt(r['mined_coverage_pct'], '{:.2f}%')} | "
                        f"{fmt(r['mined_jaccard'])} | {fmt(r['mined_cohesion'])}")
            f.write(" |\n")
    return table


def main():
    defaults = Config()
    parser = argparse.ArgumentParser(description="Run every user-assignment scenario")
    parser.add_argument("--scenarios", default=os.path.join(OUTPUT_DIR, "scenarios"),
                        help="folder of run_scenarios.py (one sub-folder per generator scenario)")
    parser.add_argument("--out", help="default: <scenarios>_ua")
    parser.add_argument("--only", nargs="+", help="only these role maps (scenario names or 'ground-truth')")
    parser.add_argument("--methods", nargs="+", choices=list(METHODS), default=list(METHODS))
    parser.add_argument("--no-llm", action="store_true", help="leave out the llm method")
    parser.add_argument("--users", type=int, default=0,
                        help="synthetic users; 0 = the real users holding one of the roles (default)")
    parser.add_argument("--min-roles", type=int, default=defaults.MIN_ROLES_PER_USER)
    parser.add_argument("--max-roles", type=int, default=defaults.MAX_ROLES_PER_USER)
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46])
    parser.add_argument("--model", default=defaults.LLM_MODEL_NAME)
    parser.add_argument("--reference", default=defaults.UA_REFERENCE_FILE)
    parser.add_argument("--no-mine", action="store_true", help="skip the role miner on the synthetic users")
    args = parser.parse_args()

    scenarios_dir = os.path.abspath(args.scenarios)
    out_root = os.path.abspath(args.out or scenarios_dir.rstrip("\\/") + "_ua")
    os.makedirs(out_root, exist_ok=True)
    maps = role_maps(scenarios_dir, defaults.GROUND_TRUTH_FILE)
    if args.only:
        maps = {k: v for k, v in maps.items() if k in args.only}
    methods = [m for m in args.methods if not (args.no_llm and m == "llm")]
    reference = load_user_assignments(args.reference) if args.reference else None

    sbert = load_sbert(defaults)
    sbert_cache, rows = {}, []
    for name, role_map in maps.items():
        users = args.users
        if not users and reference:
            users = sum(1 for rs in reference.values() if set(rs) & set(role_map)) or len(role_map)
        users = users or 100
        for method in methods:
            for seed in (args.seeds[:1] if method == "llm" else args.seeds):
                cfg = Config()
                cfg.OUTPUT_DIR = os.path.join(out_root, name, method, f"seed_{seed}")
                cfg.NUM_USERS, cfg.MIN_ROLES_PER_USER, cfg.MAX_ROLES_PER_USER = users, args.min_roles, args.max_roles
                cfg.RANDOM_SEED, cfg.LLM_MODEL_NAME = seed, args.model
                for key, value in METHODS[method].items():
                    setattr(cfg, key, value)
                record = os.path.join(cfg.OUTPUT_DIR, "run.json")
                want_mining = not args.no_mine and seed == args.seeds[0]
                if os.path.exists(record):
                    with open(record, encoding="utf-8") as f:
                        saved = json.load(f)
                    if saved.get("mining") or not want_mining:
                        rows.append(saved["row"])
                        continue
                print(f"=== {name} | {method} | seed {seed} | {users} users", flush=True)
                start = time.perf_counter()
                result = run_assignment(cfg, sbert, role_map=role_map, reference_file=args.reference or None,
                                        log=lambda m: None,
                                        progress=lambda i, n, t: print(f"  batch {i}/{n}: {t}", flush=True))
                mining = mine(cfg, sbert_cache) if want_mining else None
                row = run_row(name, method, seed, result, mining)
                save_json(record, {"row": row, "comparison": result["comparison"], "mining": mining,
                                   "settings": cfg.assignment_settings()})
                rows.append(row)
                print(f"    {time.perf_counter() - start:.0f} s  roles/user {row['roles_per_user']}"
                      + (f"  mined cov {row['mined_coverage_pct']}%  jac {row['mined_jaccard']}" if mining else ""),
                      flush=True)
        summarise(out_root)

    table = summarise(out_root)
    if not table.empty:
        with pd.option_context("display.width", 250, "display.max_columns", 30):
            print("\n" + table.to_string(index=False))
    print(f"\nResults: {out_root}")


if __name__ == "__main__":
    main()
