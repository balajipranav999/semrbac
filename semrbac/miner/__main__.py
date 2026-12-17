"""
================================================================================
Command line for the semantic role miner. It calls the notebook functions in
the same order as the last cell of the notebooks, and saves their results.

    python -m semrbac.miner                                     modified_sbert, the paper's setting
    python -m semrbac.miner --run modified_sbert modified_glove modified_fasttext modified_word2vec
    python -m semrbac.miner --run unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec
    python -m semrbac.miner --run modified_sbert_no_delta
    python -m semrbac.miner --run all
    python -m semrbac.miner --list                              the runs in configs/miner.json

For each run, as in the notebooks:
1.  load_data                         Phase 0: CSVs -> UPA matrix
2.  semantic_role_miner               "standard" strategy (Algorithm 1 path)
    semantic_role_miner_global        "global" strategy (Algorithm 2 path)
    semantic_role_miner_noclust       "noclust" strategy (noclust.py): no K-Means; FastMiner on the
                                      full UPA, then the global greedy selection
3.  create_reconstructed_upa          coverage
    perform_jaccard_mapping           closest real role for each mined role
    calculate_role_cohesion           cohesion of the mined roles and of the real roles
4.  semrbac.evaluate extras           single-permission roles, holders

Saved to outputs/miner/<run name>/:
    config.json             every setting used
    roles_<strategy>.json   the mined roles
    ua_<strategy>.json      the mined UA: for each user, the indices (into roles_<strategy>.json)
                            of the roles whose permissions the user holds in full
    jaccard_<strategy>.csv  the perform_jaccard_mapping table
    cohesion_<strategy>.csv cohesion score of every mined role
    metrics.json            all numbers
    summary.csv             one row per strategy

Set PYTHONHASHSEED=0 before running to get the same roles every time: the
miner walks through Python sets, whose order changes between runs.
================================================================================
"""

import argparse
import os
import time

import pandas as pd

from semrbac.shared import list_runs, run_names, save_json
from semrbac.evaluate.report import evaluate_roles, ground_truth_cohesion, summary_row
from semrbac.miner import embeddings, metric_module
from semrbac.miner.common import load_data
from semrbac.miner.config import DEFAULT_RUN, RUNS, Config
from semrbac.miner.noclust import semantic_role_miner_noclust


def user_assignment(UPA, roles):
    """Mined UA under the fully-held rule: user u gets role r only if u holds every permission of r,
    so UA x PA never grants a permission the user did not hold. Returns {user: [role index, ...]}."""
    held = {user: set(UPA.columns[UPA.loc[user].values.astype(bool)]) for user in UPA.index}
    return {str(user): [i for i, role in enumerate(roles) if set(role) <= perms]
            for user, perms in held.items()}


def mine(config, UPA, PD, strategy):
    """Calls semantic_role_miner(_global / _noclust) of the chosen notebook."""
    module = metric_module(config.METRIC)
    if strategy == "noclust":                           # no K-Means, so no num_clusters
        return semantic_role_miner_noclust(UPA, PD, config.METRIC, deltal=config.DELTA)
    no_delta = config.METRIC == "modified_no_delta"      # MM_sbert_experiments has no delta argument
    function = module.semantic_role_miner if strategy == "standard" else module.semantic_role_miner_global
    if no_delta:
        return function(UPA, PD, num_clusters=config.NUM_CLUSTERS)
    return function(UPA, PD, num_clusters=config.NUM_CLUSTERS, deltal=config.DELTA)


def run(config):
    out_dir = os.path.join(config.OUTPUT_DIR, config.RUN_NAME)
    os.makedirs(out_dir, exist_ok=True)
    save_json(os.path.join(out_dir, "config.json"), config.to_dict())
    print(f"\n=== Run: {config.RUN_NAME} | embedding {config.EMBEDDING} | metric {config.METRIC} "
          f"| K={config.NUM_CLUSTERS} | delta={config.DELTA} ===")

    embeddings.use(config.EMBEDDING)
    perm_assign_df, PD, UPA = load_data(config.PERMISSIONS_FILE, config.USERS_FILE)
    vectors = embeddings.generate_permission_vectors(PD)

    metrics = {"run": config.RUN_NAME, "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"),
               "ground_truth_cohesion": ground_truth_cohesion(perm_assign_df, vectors), "strategies": {}}
    rows = []
    for strategy in config.STRATEGIES:
        print("\n" + "=" * 70 + f"\nRUNNING {strategy.upper()} MINER\n" + "=" * 70)
        start = time.perf_counter()
        roles = mine(config, UPA, PD, strategy)
        seconds = round(time.perf_counter() - start, 2)

        numbers, mapping, scores = evaluate_roles(UPA, perm_assign_df, roles, vectors,
                                                  name=f"Mined Roles ({strategy})")
        numbers["seconds"] = seconds
        metrics["strategies"][strategy] = numbers
        save_json(os.path.join(out_dir, f"roles_{strategy}.json"), [sorted(r) for r in roles])
        ua = user_assignment(UPA, [sorted(r) for r in roles])
        save_json(os.path.join(out_dir, f"ua_{strategy}.json"), ua)
        numbers.setdefault("extra", {})["roles_per_user"] = round(
            sum(len(v) for v in ua.values()) / max(len(ua), 1), 2)
        mapping.to_csv(os.path.join(out_dir, f"jaccard_{strategy}.csv"), index=False)
        pd.DataFrame({"role": [f"Role_{i + 1}" for i in range(len(roles))],
                      "size": [len(r) for r in roles],
                      "cohesion": [round(float(s), 4) for s in scores]}).to_csv(
            os.path.join(out_dir, f"cohesion_{strategy}.csv"), index=False)
        rows.append({"run": config.RUN_NAME, "strategy": strategy, **summary_row(numbers), "seconds": seconds})

    save_json(os.path.join(out_dir, "metrics.json"), metrics)
    summary = pd.DataFrame(rows)
    summary.to_csv(os.path.join(out_dir, "summary.csv"), index=False)
    print("\n" + "=" * 70 + "\nCOMPARISON RESULTS\n" + "=" * 70)
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(summary.to_string(index=False))
    print(f"\nResults saved to: {out_dir}")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.miner", description="SemRBAC semantic role miner")
    parser.add_argument("--run", nargs="+", default=[DEFAULT_RUN], metavar="NAME",
                        help=f"one or more run names from configs/miner.json, or 'all' (default: {DEFAULT_RUN})")
    parser.add_argument("--list", action="store_true", help="list the runs and stop")
    args = parser.parse_args(argv)
    if args.list:
        list_runs(RUNS)
        return
    configs = [Config.for_run(RUNS, name) for name in run_names(RUNS, args.run)]   # all checked before any starts
    if os.environ.get("PYTHONHASHSEED") is None:
        print("Note: PYTHONHASHSEED is not set, so roles can differ slightly between runs "
              "(set PYTHONHASHSEED=0 to repeat a run exactly).")
    print("--- STARTING SEMANTIC ROLE MINER ---")
    for config in configs:
        run(config)
    print("\n--- MINER FINISHED ---")


if __name__ == "__main__":
    main()
