"""
================================================================================
cohesion.py  -  cohesion of saved roles, measured with other embeddings

The miner's modified metric uses the cohesion of a role (mean pairwise cosine
similarity of its permission descriptions) to pick roles. Scoring the result
with the same embedding is circular, so this re-scores saved roles with
embeddings the miner did not use: Word2Vec and GloVe by default (static word
vectors, a description = the mean of its word vectors).

    python -m semrbac.evaluate.cohesion                         every outputs/miner and outputs/baselines run,
                                                                plus the released LLM baselines
    python -m semrbac.evaluate.cohesion --embeddings sbert word2vec glove fasttext   (the miner tables)
    python -m semrbac.evaluate.cohesion --roles outputs/miner/modified_sbert/roles_global.json

For each roles file and embedding:
    cohesion_mean        mean over all roles (a one-permission role counts as 1.0, as in the miner)
    cohesion_multi_perm  mean over roles with two or more permissions (the fairer number)
The ground-truth (Azure) roles are scored the same way, for reference.

Writes outputs/miner/cohesion_by_embedding.csv and .md (or --out).
================================================================================
"""

import argparse
import glob
import importlib
import json
import os

import numpy as np
import pandas as pd

from semrbac.evaluate.report import ground_truth_roles
from semrbac.miner.common import load_data
from semrbac.miner.config import DEFAULT_RUN, RUNS, Config
from semrbac.shared import OUTPUT_ROOT, REPO_ROOT

DEFAULT_EMBEDDINGS = ("word2vec", "glove")


def role_cohesion(role, vectors):
    """Mean pairwise cosine similarity of the role's permission vectors; 1.0 for fewer than two.
    A permission whose description has no known word (zero vector) counts as similarity 0."""
    vecs = [vectors[p] for p in role if p in vectors]
    if len(vecs) < 2:
        return 1.0
    m = np.vstack(vecs).astype(float)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    m = np.divide(m, norms, out=np.zeros_like(m), where=norms > 0)
    sim = m @ m.T
    n = len(vecs)
    return float((sim.sum() - np.trace(sim)) / (n * (n - 1)))


def cohesion_numbers(roles, vectors):
    scores = [role_cohesion(r, vectors) for r in roles]
    multi = [s for r, s in zip(roles, scores) if len(r) > 1]
    return {"roles": len(roles),
            "cohesion_mean": round(float(np.mean(scores)), 4) if scores else None,
            "cohesion_multi_perm": round(float(np.mean(multi)), 4) if multi else None,
            "multi_perm_roles": len(multi)}


def load_roles(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return [frozenset(r) for r in (raw.values() if isinstance(raw, dict) else raw)]


def default_roles_files():
    """Every outputs/miner and outputs/baselines run, plus the released LLM baselines (data/synthetic)."""
    files = []
    for component in ("miner", "baselines"):
        files += sorted(glob.glob(os.path.join(OUTPUT_ROOT, component, "*", "roles_*.json")))
    files += sorted(glob.glob(os.path.join(REPO_ROOT, "data", "synthetic", "*_baselines_*", "*", "roles.json")))
    return files


def label_of(path):
    """outputs/miner/modified_sbert/roles_global.json -> (miner, modified_sbert, global)."""
    folder = os.path.dirname(os.path.abspath(path))
    strategy = os.path.splitext(os.path.basename(path))[0].removeprefix("roles_")
    return os.path.basename(os.path.dirname(folder)), os.path.basename(folder), strategy


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m semrbac.evaluate.cohesion",
                                     description="Cohesion of saved roles with other embeddings")
    parser.add_argument("--roles", nargs="+", help="roles files (default: every outputs/miner and outputs/baselines run)")
    parser.add_argument("--embeddings", nargs="+", default=list(DEFAULT_EMBEDDINGS),
                        help=f"embeddings to score with (default: {' '.join(DEFAULT_EMBEDDINGS)})")
    parser.add_argument("--run", default=DEFAULT_RUN, choices=list(RUNS), metavar="NAME",
                        help="miner run whose data files are used (default: %(default)s)")
    parser.add_argument("--out", default=os.path.join(OUTPUT_ROOT, "miner"), help="output folder")
    args = parser.parse_args(argv)

    config = Config.for_run(RUNS, args.run)
    perm_assign_df, PD, _ = load_data(config.PERMISSIONS_FILE, config.USERS_FILE)
    files = args.roles or default_roles_files()
    role_sets = {"ground truth": ground_truth_roles(perm_assign_df)}
    labels = {"ground truth": ("data", "azure", "ground truth")}
    for path in files:
        role_sets[path] = load_roles(path)
        labels[path] = label_of(path)

    rows = []
    for name in args.embeddings:
        vectors = importlib.import_module(f"semrbac.miner.embeddings.{name}").generate_permission_vectors(PD)
        zero = sum(1 for v in vectors.values() if not np.any(v))
        if zero:
            print(f"  {name}: {zero} permission description(s) have no known word (zero vector)")
        for key, roles in role_sets.items():
            component, run, strategy = labels[key]
            rows.append({"component": component, "run": run, "strategy": strategy, "embedding": name,
                         **cohesion_numbers(roles, vectors)})

    table = pd.DataFrame(rows)
    wide = table.pivot_table(index=["component", "run", "strategy", "roles"], columns="embedding",
                             values=["cohesion_mean", "cohesion_multi_perm"], sort=False)
    wide.columns = [f"{metric}_{emb}" for metric, emb in wide.columns]
    wide = wide.reset_index()
    os.makedirs(args.out, exist_ok=True)
    wide.to_csv(os.path.join(args.out, "cohesion_by_embedding.csv"), index=False)
    with open(os.path.join(args.out, "cohesion_by_embedding.md"), "w", encoding="utf-8") as f:
        f.write(wide.to_markdown(index=False, floatfmt=".4f"))
        f.write("\n\ncohesion_mean counts a one-permission role as 1.0; cohesion_multi_perm leaves those roles out.\n")
    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(wide.to_string(index=False))
    print(f"\nSaved to {os.path.join(args.out, 'cohesion_by_embedding.csv')} (and .md)")
    return wide


if __name__ == "__main__":
    main()
