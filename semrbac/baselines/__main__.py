"""
================================================================================
Command line for the baselines.

    python -m semrbac.baselines                          llm (needs Ollama)
    python -m semrbac.baselines --run llm llm_with_upa
    python -m semrbac.baselines --list                   the runs in configs/baselines.json

    # score the released answers without calling the model:
    python -m semrbac.baselines --run llm \
        --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm

For each run:
1.  Loads the data (users, permissions, ground-truth roles).
2.  Asks the language model for roles (or, with --saved-answers, reads the answers of a saved run).
3.  Scores the roles with semrbac.evaluate against the ground truth (Azure's
    own roles), the same scoring every method gets.
4.  Saves to outputs/baselines/<run name>/ (or <run name>_saved_answers/):
        config.json      every setting used
        roles.json       the roles (lists of permission names)
        role_names.json  the names the model gave the roles
        jaccard.csv      closest ground-truth role for each role
        metrics.json     all numbers
        prompts/, responses/, llm_log.json   every prompt and answer
================================================================================
"""

import argparse
import os
import time

import pandas as pd

from semrbac.baselines.config import DEFAULT_RUN, RUNS, Config
from semrbac.baselines.llm import mine_llm
from semrbac.evaluate.report import evaluate_roles, summary_row, user_permissions
from semrbac.miner import embeddings
from semrbac.miner.common import load_data
from semrbac.shared import list_runs, run_names, save_json


def run(config, saved_answers=None):
    if saved_answers and not os.path.isdir(os.path.join(saved_answers, "responses")):
        raise FileNotFoundError(f"--saved-answers needs a run folder with a responses/ subfolder: {saved_answers}")
    out_dir = os.path.join(config.OUTPUT_DIR, config.RUN_NAME + ("_saved_answers" if saved_answers else ""))
    os.makedirs(out_dir, exist_ok=True)
    save_json(os.path.join(out_dir, "config.json"), config.to_dict())
    print(f"\n=== Baseline: {config.BASELINE} ({config.RUN_NAME})"
          f"{' - from saved answers' if saved_answers else ''} ===")

    perm_assign_df, PD, UPA = load_data(config.PERMISSIONS_FILE, config.USERS_FILE)
    user_perms = user_permissions(UPA)

    print("Mining roles...")
    start = time.perf_counter()
    roles, role_names, log = mine_llm(PD, config, out_dir,
                                      user_perms if config.BASELINE == "llm_with_upa" else None, saved_answers)
    save_json(os.path.join(out_dir, "llm_log.json"), log)
    seconds = round(time.perf_counter() - start, 2)

    print("Evaluating...")
    embeddings.use(config.EMBEDDING)
    vectors = embeddings.generate_permission_vectors(PD)
    numbers, mapping, _ = evaluate_roles(UPA, perm_assign_df, roles, vectors, name=f"{config.BASELINE} roles")
    numbers["seconds"] = seconds

    save_json(os.path.join(out_dir, "roles.json"), [sorted(r) for r in roles])
    save_json(os.path.join(out_dir, "role_names.json"), role_names)
    mapping.to_csv(os.path.join(out_dir, "jaccard.csv"), index=False)
    save_json(os.path.join(out_dir, "metrics.json"), {"run": config.RUN_NAME, "baseline": config.BASELINE,
                                                       **numbers})

    print(f"  -> {len(roles)} roles | coverage {numbers['coverage_pct']}% | "
          f"mean Jaccard {numbers['jaccard_mean']} | mean cohesion {numbers['cohesion_mean']} | {seconds}s")
    print(f"Results saved to: {out_dir}")
    return {"run": config.RUN_NAME, "baseline": config.BASELINE, **summary_row(numbers), "seconds": seconds}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.baselines",
                                     description="SemRBAC: LLM baselines")
    parser.add_argument("--run", nargs="+", default=[DEFAULT_RUN], metavar="NAME",
                        help=f"one or more run names from configs/baselines.json, or 'all' "
                             f"(default: {DEFAULT_RUN})")
    parser.add_argument("--list", action="store_true", help="list the runs and stop")
    parser.add_argument("--saved-answers", default=None, metavar="FOLDER",
                        help="a saved run folder (with responses/): score its answers instead of calling "
                             "the model; use with a single --run")
    args = parser.parse_args(argv)
    if args.list:
        list_runs(RUNS)
        return
    names = run_names(RUNS, args.run)
    if args.saved_answers and len(names) > 1:
        parser.error("--saved-answers takes exactly one --run")
    configs = [Config.for_run(RUNS, name) for name in names]
    print("--- STARTING LLM BASELINES ---")
    rows = [run(config, args.saved_answers) for config in configs]
    if len(rows) > 1:
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print("\n" + pd.DataFrame(rows).to_string(index=False))
    print("\n--- LLM BASELINES FINISHED ---")


if __name__ == "__main__":
    main()
