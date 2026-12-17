"""
================================================================================
noclust.py  -  the miner without the K-Means step ("noclust" strategy)

The two notebook strategies both cluster the permissions first:
  standard  K-Means -> FastMiner AND greedy selection inside each cluster
  global    K-Means -> FastMiner inside each cluster -> ONE greedy selection
            over the pooled candidates against the full UPA
So in both, no candidate role can mix permissions from two clusters.

noclust drops the clustering: FastMiner runs on the full UPA (candidates are the
users' permission sets and their pairwise intersections) and the global greedy
selection of the chosen metric (delta_approx_rmp_global in modified.py,
modified_no_delta.py or unmodified.py, unchanged) picks the roles. With the
unmodified metric this is the classic delta-approx RMP.

Kept out of the metric files because those must match the notebooks exactly
(tests/test_miner_notebook_sync.py).

    python -m semrbac.miner --run modified_sbert_noclust unmodified_sbert_noclust
================================================================================
"""

from typing import List

import pandas as pd

from semrbac.miner import metric_module
from semrbac.miner.common import fast_miner
from semrbac.miner.embeddings import generate_permission_vectors


def semantic_role_miner_noclust(upa_df: pd.DataFrame, descriptions_df: pd.DataFrame, metric: str,
                                deltal: float = None) -> List[frozenset]:
    """No-clustering role mining with the greedy selection of `metric`
    (modified | modified_no_delta | unmodified). deltal is ignored by modified_no_delta."""
    module = metric_module(metric)
    upa = {u: set(row[row == 1].index) for u, row in upa_df.iterrows()}
    upa = {u: p for u, p in upa.items() if p}

    candidates = fast_miner(upa)
    print(f"--- Candidates from the full UPA (no clustering): {len(candidates)} ---")
    if metric == "unmodified":
        final_roles = module.delta_approx_rmp_global(upa, candidates, deltal)
    else:
        vectors = generate_permission_vectors(descriptions_df)
        if metric == "modified_no_delta":
            final_roles = module.delta_approx_rmp_global(upa, candidates, permission_vectors=vectors, alpha=0.5)
        else:
            final_roles = module.delta_approx_rmp_global(upa, candidates, deltal, permission_vectors=vectors,
                                                         alpha=0.5)
    print(f"  > Final Selected Roles: {len(final_roles)}")
    return final_roles
