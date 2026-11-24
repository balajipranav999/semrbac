"""
================================================================================
Command line for the role annotator.

    python -m semrbac.annotate                       azure: the 115 Microsoft Entra roles
    python -m semrbac.annotate --run azure aws
    python -m semrbac.annotate --list                the runs in configs/annotate.json
    python -m semrbac.annotate --permissions my_perms.csv --roles my_roles.csv --name mycloud
                                                     your own catalogue (--roles, --users optional)

For each run:
1.  Loads the catalogue (semrbac.shared: load_permissions, load_role_descriptions,
    count_holders).
2.  Scores every role (scores.py: annotate_catalogue):
        cohesion           relatedness of a role's permissions to each other
                           (mean pairwise cosine similarity of their descriptions,
                           computed by the miner's compute_cohesion(); a 1-permission
                           role gets no score here instead of the notebooks' 1.0)
        purpose_alignment  match between a role's permissions and the role's own
                           description (mean cosine similarity role text <-> permission text)
        tiers              HIGH / MID / LOW for both scores
        flags              single-permission, broad, off-purpose, no-description, unused
3.  Saves to outputs/annotate/<run name>/:
        role_scores.csv    one row per role: size, holders, cohesion, purpose alignment,
                           HIGH/MID/LOW tiers, flags, least-aligned permissions
        flagged_roles.csv  only the roles with at least one flag
        summary.json       catalogue-level averages, tier counts, cut-offs, flag counts
        config.json        every setting used
================================================================================
"""

import argparse
import os

import pandas as pd

from semrbac.annotate.config import DEFAULT_RUN, RUNS, Config, own_catalogue
from semrbac.annotate.scores import annotate_catalogue, summarise
from semrbac.shared import count_holders, list_runs, load_permissions, load_role_descriptions, run_names, save_json


def run(config):
    out_dir = os.path.join(config.OUTPUT_DIR, config.RUN_NAME)
    os.makedirs(out_dir, exist_ok=True)
    print(f"\n=== {config.DATASET_NAME} catalogue ({config.RUN_NAME}) | embedding {config.EMBEDDING_BACKEND}"
          f"{':' + str(config.EMBEDDING_MODEL) if config.EMBEDDING_MODEL else ''} ===")

    print("Loading catalogue...")
    permissions = load_permissions(config.PERMISSIONS_FILE)
    role_text = load_role_descriptions(config.ROLES_FILE)
    holders = count_holders(config.USERS_FILE)
    print(f"  -> {permissions['Role'].nunique()} roles, {permissions['Permission'].nunique()} permissions, "
          f"{len(role_text)} role descriptions{'' if holders is None else ', with user counts'}")

    print("Scoring roles...")
    table, cutoffs = annotate_catalogue(permissions, role_text, config, holders)
    summary = summarise(table, cutoffs)

    table.to_csv(os.path.join(out_dir, "role_scores.csv"), index=False)
    flagged = table[table["flags"] != ""].sort_values(["cohesion", "purpose_alignment"], na_position="last")
    flagged.to_csv(os.path.join(out_dir, "flagged_roles.csv"), index=False)
    save_json(os.path.join(out_dir, "summary.json"), {"dataset": config.DATASET_NAME, **summary})
    save_json(os.path.join(out_dir, "config.json"), config.to_dict())

    print(f"  -> Mean cohesion {summary['cohesion']['mean']} | mean purpose alignment "
          f"{summary['purpose_alignment']['mean']}")
    print(f"  -> Cohesion tiers {summary['cohesion_tiers']} | alignment tiers {summary['alignment_tiers']}")
    print(f"  -> Flags: {summary['flags'] or 'none'}")
    if len(flagged):
        print("\nRoles to review (lowest cohesion first; single-permission roles last):")
        cols = ["role", "permissions", "cohesion", "purpose_alignment", "flags"]
        with pd.option_context("display.width", 200):
            print(flagged[cols].head(10).to_string(index=False))
    print(f"\nResults saved to: {out_dir}")
    return table, summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.annotate",
                                     description="SemRBAC role annotator (role-quality scores)")
    parser.add_argument("--run", nargs="+", metavar="NAME",
                        help=f"one or more run names from configs/annotate.json, or 'all' "
                             f"(default: {DEFAULT_RUN})")
    parser.add_argument("--list", action="store_true", help="list the runs and stop")
    own = parser.add_argument_group("your own catalogue (instead of --run)")
    own.add_argument("--permissions", metavar="FILE", help="CSV: role, permission, description")
    own.add_argument("--roles", metavar="FILE", help="CSV: role, role description (optional)")
    own.add_argument("--users", metavar="FILE", help="CSV: user, role(s) (optional)")
    own.add_argument("--name", default="custom", help="dataset and output folder name (default: custom)")
    args = parser.parse_args(argv)
    if args.list:
        list_runs(RUNS)
        return
    if args.permissions:
        if args.run:
            parser.error("use either --run or --permissions, not both")
        configs = [own_catalogue(args.permissions, args.roles, args.users, args.name)]
    else:
        configs = [Config.for_run(RUNS, name) for name in run_names(RUNS, args.run or [DEFAULT_RUN])]
    print("--- STARTING ROLE ANNOTATOR ---")
    for config in configs:
        run(config)
    print("\n--- ANNOTATOR FINISHED ---")


if __name__ == "__main__":
    main()
