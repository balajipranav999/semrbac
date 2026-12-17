"""
================================================================================
config.py  -  miner settings and their defaults. The named runs of the paper are
in configs/miner.json; each run changes only the settings it lists.

    USERS_FILE, PERMISSIONS_FILE   the input data (users' permissions; Azure's roles)
    EMBEDDING                      embedding model for the permission descriptions
    METRIC                         scoring rule for candidate roles (see semrbac/miner/README.md)
    NUM_CLUSTERS                   K-Means clusters the permissions are split into
    DELTA                          stop once (1 - DELTA) of the assignments are covered
    STRATEGIES                     standard (per cluster), global (candidates per cluster, one
                                   selection over all) and/or noclust (no clustering at all)
    OUTPUT_DIR                     results go to OUTPUT_DIR/<run name>/

A run is a name plus the settings that differ from these defaults:

    python -m semrbac.miner --list                  the runs in configs/miner.json
    python -m semrbac.miner --run modified_sbert    one run
    python -m semrbac.miner --run all               all of them

To try another setting, add a run to configs/miner.json.

Fixed inside the miner functions: alpha = 0.5, K-Means random_state = 42,
Jaccard bands 0.7 / 0.3, cohesion 1.0 for single-permission roles.
================================================================================
"""

import os

from semrbac.shared import AZURE_DIR, OUTPUT_ROOT, Settings, check_files_exist, load_runs
from semrbac.miner import METRICS, STRATEGIES
from semrbac.miner.embeddings import EMBEDDINGS


class Config(Settings):
    """All miner settings, with the values used in the paper."""
    COMPONENT = "miner"

    def __init__(self):
        self.RUN_NAME = "defaults"

        # --- Input data ---
        self.USERS_FILE = os.path.join(AZURE_DIR, "Azure_User_Assignment.csv")
        self.PERMISSIONS_FILE = os.path.join(AZURE_DIR, "Azure_Permission_Assignment.csv")

        # --- Method ---
        # EMBEDDING : sbert | glove | fasttext | word2vec   (tfidf = install checks only)
        # METRIC    : modified          coverage x semantic cohesion
        #             modified_no_delta the same, run until full coverage (DELTA ignored)
        #             unmodified        coverage only (the baseline metric)
        self.EMBEDDING = "sbert"
        self.METRIC = "modified"
        self.NUM_CLUSTERS = 5
        self.DELTA = 0.1
        self.STRATEGIES = ["standard", "global"]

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


# The named runs of the paper, from configs/miner.json.
RUNS = load_runs("miner")
DEFAULT_RUN = "modified_sbert"
