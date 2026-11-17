"""
================================================================================
Command line: score any saved set of roles exactly like the miner and the
baselines are scored (see semrbac/evaluate/report.py).

    python -m semrbac.evaluate --roles outputs/baselines/syntactic/roles.json
    python -m semrbac.evaluate --roles my_roles.json --assignment my_assignment.json \
                               --config configs/evaluate/quickstart_tfidf.json

--roles       JSON list of roles, each a list of permission names
              (or {"role name": [permissions], ...})
--assignment  optional JSON {user: [role index, ...]}; without it a user gets
              every role whose permissions they all hold
--config      which data files and which embedding to measure cohesion with
              (default configs/evaluate/base.json; any file in configs/miner/ works too)

Writes evaluation.json and jaccard.csv next to the roles file (or to --out).
================================================================================
"""

import argparse
import json
import os

from semrbac.data import save_json
from semrbac.evaluate.report import evaluate_roles, ground_truth_cohesion
from semrbac.miner import embeddings
from semrbac.miner.common import load_data
from semrbac.miner.config import Config


def load_roles(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    items = raw.values() if isinstance(raw, dict) else raw
    return [frozenset(r) for r in items]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.evaluate", description="Evaluate a saved set of roles")
    parser.add_argument("--roles", required=True)
    parser.add_argument("--assignment")
    parser.add_argument("--config", default="configs/evaluate/base.json")
    parser.add_argument("--out", help="output folder (default: next to the roles file)")
    args = parser.parse_args(argv)

    config = Config().load_json(args.config)
    embeddings.use(config.EMBEDDING)
    perm_assign_df, PD, UPA = load_data(config.PERMISSIONS_FILE, config.USERS_FILE)
    vectors = embeddings.generate_permission_vectors(PD)

    roles = load_roles(args.roles)
    assignment = None
    if args.assignment:
        with open(args.assignment, encoding="utf-8") as f:
            assignment = {u: [int(i) for i in idx] for u, idx in json.load(f).items()}
    unknown = set().union(*roles) - set(PD["Permission"]) if roles else set()
    if unknown:
        print(f"  !! {len(unknown)} permission(s) in the roles file are not in the dataset (no vector, never held).")

    numbers, mapping, _ = evaluate_roles(UPA, perm_assign_df, roles, vectors, assignment, name="Roles from file")
    numbers["ground_truth_cohesion"] = ground_truth_cohesion(perm_assign_df, vectors)
    out = args.out or os.path.dirname(os.path.abspath(args.roles))
    os.makedirs(out, exist_ok=True)
    save_json(os.path.join(out, "evaluation.json"), {"roles_file": args.roles, "config": config.CONFIG_NAME, **numbers})
    mapping.to_csv(os.path.join(out, "jaccard.csv"), index=False)
    print(json.dumps(numbers, indent=2, default=str))
    print(f"\nSaved to: {out}")


if __name__ == "__main__":
    main()
