"""
================================================================================
Command line: score any saved set of roles exactly like the miner's roles are
scored (see semrbac/evaluate/report.py).

    python -m semrbac.evaluate --roles outputs/miner/modified_sbert/roles_standard.json
    python -m semrbac.evaluate --roles my_roles.json --run quickstart_tfidf

--roles       JSON list of roles, each a list of permission names
              (or {"role name": [permissions], ...})
--run         a miner run name (configs/miner.json): its data files and its
              EMBEDDING (used for cohesion) are used (default modified_sbert)

The roles are compared with the ground truth (Azure's own roles). A user counts
as holding a role only when they hold all of its permissions.
Writes evaluation.json and jaccard.csv next to the roles file (or to --out).
================================================================================
"""

import argparse
import json
import os

from semrbac.shared import save_json
from semrbac.evaluate.report import evaluate_roles, ground_truth_cohesion
from semrbac.miner import embeddings
from semrbac.miner.common import load_data
from semrbac.miner.config import DEFAULT_RUN, RUNS, Config


def load_roles(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    items = raw.values() if isinstance(raw, dict) else raw
    return [frozenset(r) for r in items]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.evaluate", description="Evaluate a saved set of roles")
    parser.add_argument("--roles", required=True)
    parser.add_argument("--run", default=DEFAULT_RUN, choices=list(RUNS), metavar="NAME",
                        help=f"miner run whose data and embedding are used (default: {DEFAULT_RUN})")
    parser.add_argument("--out", help="output folder (default: next to the roles file)")
    args = parser.parse_args(argv)

    config = Config.for_run(RUNS, args.run)
    embeddings.use(config.EMBEDDING)
    perm_assign_df, PD, UPA = load_data(config.PERMISSIONS_FILE, config.USERS_FILE)
    vectors = embeddings.generate_permission_vectors(PD)

    roles = load_roles(args.roles)
    unknown = set().union(*roles) - set(PD["Permission"]) if roles else set()
    if unknown:
        print(f"  !! {len(unknown)} permission(s) in the roles file are not in the dataset (no vector, never held).")

    numbers, mapping, _ = evaluate_roles(UPA, perm_assign_df, roles, vectors, name="Roles from file")
    numbers["ground_truth_cohesion"] = ground_truth_cohesion(perm_assign_df, vectors)
    out = args.out or os.path.dirname(os.path.abspath(args.roles))
    os.makedirs(out, exist_ok=True)
    save_json(os.path.join(out, "evaluation.json"), {"roles_file": args.roles, "run": config.RUN_NAME, **numbers})
    mapping.to_csv(os.path.join(out, "jaccard.csv"), index=False)
    print(json.dumps(numbers, indent=2, default=str))
    print(f"\nSaved to: {out}")


if __name__ == "__main__":
    main()
