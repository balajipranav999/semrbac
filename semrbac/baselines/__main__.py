"""
================================================================================
Command line for the baselines.

    python -m semrbac.baselines --config configs/baselines/syntactic.json
    python -m semrbac.baselines --config configs/baselines/syntactic.json configs/baselines/boolean.json

For each config:
1.  Loads the data with semrbac.miner.common.load_data, like the miner.
2.  Runs the baseline named in BASELINE.
3.  Scores the roles with semrbac.evaluate, exactly like the miner.
4.  Saves to outputs/baselines/<config name>/:
        config.json      every setting used
        roles.json       the roles (lists of permission names)
        role_names.json  names the LLM gave the roles (LLM baselines only)
        assignment.json  user -> role indexes
        jaccard.csv      closest real role for each role
        metrics.json     all numbers
        prompts/, responses/, llm_log.json   every prompt and answer (LLM baselines only)
================================================================================
"""

import argparse
import os
import time

import pandas as pd

from semrbac.baselines.boolean import mine_boolean
from semrbac.baselines.config import Config
from semrbac.baselines.llm import mine_llm
from semrbac.baselines.syntactic import mine_syntactic
from semrbac.data import save_json
from semrbac.evaluate.coverage import assign_roles
from semrbac.evaluate.report import evaluate_roles, summary_row, user_permissions
from semrbac.miner import embeddings
from semrbac.miner.common import load_data


def run_config(config):
    out_dir = os.path.join(config.OUTPUT_DIR, config.CONFIG_NAME)
    os.makedirs(out_dir, exist_ok=True)
    save_json(os.path.join(out_dir, "config.json"), config.to_dict())
    print(f"\n=== Baseline: {config.BASELINE} ({config.CONFIG_NAME}) ===")

    perm_assign_df, PD, UPA = load_data(config.PERMISSIONS_FILE, config.USERS_FILE)
    user_perms = user_permissions(UPA)

    print("Mining roles...")
    start = time.perf_counter()
    role_names, assignment, extra = None, None, {}
    if config.BASELINE == "syntactic":
        roles = mine_syntactic(user_perms, config.DELTA)
    elif config.BASELINE == "boolean":
        roles, assignment = mine_boolean(user_perms, config.BOOLEAN_THRESHOLD, config.BOOLEAN_BONUS,
                                         config.BOOLEAN_PENALTY, config.MAX_ROLES)
    else:
        roles, role_names, extra = mine_llm(PD, config, out_dir,
                                            user_perms if config.BASELINE == "llm_upa" else None)
        save_json(os.path.join(out_dir, "llm_log.json"), extra)
    seconds = round(time.perf_counter() - start, 2)
    if assignment is None:
        assignment = assign_roles(user_perms, roles, config.ASSIGNMENT_MIN_OVERLAP)

    print("Evaluating...")
    embeddings.use(config.EMBEDDING)
    vectors = embeddings.generate_permission_vectors(PD)
    numbers, mapping, _ = evaluate_roles(UPA, perm_assign_df, roles, vectors, assignment,
                                         name=f"{config.BASELINE} roles")
    numbers["seconds"] = seconds

    save_json(os.path.join(out_dir, "roles.json"), [sorted(r) for r in roles])
    save_json(os.path.join(out_dir, "assignment.json"), {u: idx for u, idx in sorted(assignment.items()) if idx})
    if role_names is not None:
        save_json(os.path.join(out_dir, "role_names.json"), role_names)
    mapping.to_csv(os.path.join(out_dir, "jaccard.csv"), index=False)
    save_json(os.path.join(out_dir, "metrics.json"), {"config": config.CONFIG_NAME, "baseline": config.BASELINE,
                                                       **numbers})

    rec = numbers["extra"]["reconstruction"]
    print(f"  -> {len(roles)} roles | coverage {numbers['coverage_pct']}% | false positives {rec['false_positives']} | "
          f"mean Jaccard {numbers['jaccard_mean']} | mean cohesion {numbers['cohesion_mean']} | {seconds}s")
    print(f"Results saved to: {out_dir}")
    return {"config": config.CONFIG_NAME, "baseline": config.BASELINE, **summary_row(numbers), "seconds": seconds}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.baselines", description="SemRBAC baselines")
    parser.add_argument("--config", nargs="+", required=True,
                        help="one or more JSON configs, e.g. configs/baselines/syntactic.json")
    args = parser.parse_args(argv)
    print("--- STARTING BASELINES ---")
    rows = [run_config(Config().load_json(path)) for path in args.config]
    if len(rows) > 1:
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print("\n" + pd.DataFrame(rows).to_string(index=False))
    print("\n--- BASELINES FINISHED ---")


if __name__ == "__main__":
    main()
