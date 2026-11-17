"""
================================================================================
semrbac.miner  -  the semantic role miner

The notebook functions as Python files, so they can be imported and run from
the command line:

  common.py             shared by all notebooks: data loading (Phase 0), K-Means
                        clustering, FastMiner, coverage, Jaccard, cohesion
  modified.py           "modified metric" selection     (MM_sbert / MM_glove / MM_fasttext / MM_word2vec)
  modified_no_delta.py  modified metric, no coverage target (MM_sbert_experiments)
  unmodified.py         "unmodified metric" selection   (UM_sbert / UM_glove / UM_fasttext / UM_word2vec)
  embeddings/           generate_permission_vectors() of each notebook (+ TF-IDF for install checks)
  __init__.py   this file: metric_module()
  config.py     settings read from configs/miner/*.json
  __main__.py   command line; saves results to outputs/miner/

    python -m semrbac.miner --config configs/miner/modified_sbert.json

The notebooks themselves are in notebooks/ModifiedMetrics/ and
notebooks/UnmodifiedMetrics/.
================================================================================
"""

import importlib

# Selection metric -> file with that notebook's semantic_role_miner / semantic_role_miner_global.
METRICS = {
    "modified": "semrbac.miner.modified",
    "modified_no_delta": "semrbac.miner.modified_no_delta",
    "unmodified": "semrbac.miner.unmodified",
}
STRATEGIES = ("standard", "global")


def metric_module(name: str):
    """The module holding the miner functions for this selection metric."""
    if name not in METRICS:
        raise ValueError(f"Unknown METRIC '{name}'; choose from {tuple(METRICS)}")
    return importlib.import_module(METRICS[name])
