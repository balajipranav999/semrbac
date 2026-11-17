"""
================================================================================
config.py  -  miner settings

The settings the notebooks set at the top of their first cell, read from a JSON
file in configs/miner/ instead:

    notebook                          setting here
    pd.read_csv('Azure_..._Assignment.csv')  USERS_FILE, PERMISSIONS_FILE
    CHOSEN_K = 5                      NUM_CLUSTERS
    delta = 0.1                       DELTA
    which notebook (MM_ / UM_ / ...)  METRIC
    which notebook (_sbert / _glove)  EMBEDDING
    the two runs in the last cell     STRATEGIES (standard, global)

Everything else (alpha = 0.5, K-Means random_state = 42, Jaccard bands 0.7 / 0.3,
cohesion 1.0 for single-permission roles) is fixed inside the miner functions.
================================================================================
"""

import os

from semrbac.data import AZURE_DIR, OUTPUT_ROOT, Settings, check_files_exist
from semrbac.miner import METRICS, STRATEGIES
from semrbac.miner.embeddings import EMBEDDINGS


class Config(Settings):
    """All miner settings. The values here are the notebook defaults; JSON configs override them."""
    COMPONENT = "miner"

    def __init__(self):
        self.CONFIG_NAME = "defaults"

        # --- Input data (the notebooks read these two files) ---
        self.USERS_FILE = os.path.join(AZURE_DIR, "Azure_User_Assignment.csv")
        self.PERMISSIONS_FILE = os.path.join(AZURE_DIR, "Azure_Permission_Assignment.csv")

        # --- Which notebook ---
        # EMBEDDING : sbert | glove | fasttext | word2vec   (tfidf = install checks only)
        # METRIC    : modified          -> MM_* notebooks
        #             modified_no_delta -> MM_sbert_experiments (DELTA is ignored)
        #             unmodified        -> UM_* notebooks
        self.EMBEDDING = "sbert"
        self.METRIC = "modified"

        # --- Notebook settings ---
        self.NUM_CLUSTERS = 5          # CHOSEN_K
        self.DELTA = 0.1               # delta: stop at (1 - DELTA) coverage
        self.STRATEGIES = ["standard", "global"]   # semantic_role_miner / semantic_role_miner_global

        # --- Output ---
        self.OUTPUT_DIR = os.path.join(OUTPUT_ROOT, "miner")

    def validate(self):
        if self.EMBEDDING not in EMBEDDINGS:
            raise ValueError(f"EMBEDDING must be one of {EMBEDDINGS}, got '{self.EMBEDDING}'")
        if self.METRIC not in METRICS:
            raise ValueError(f"METRIC must be one of {tuple(METRICS)}, got '{self.METRIC}'")
        bad = [s for s in self.STRATEGIES if s not in STRATEGIES]
        if bad:
            raise ValueError(f"Unknown strategies {bad}; choose from {STRATEGIES}")
        if not 0.0 <= float(self.DELTA) < 1.0:
            raise ValueError("DELTA must be between 0 and 1")
        check_files_exist(self.USERS_FILE, self.PERMISSIONS_FILE)
