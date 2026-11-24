"""
config.py  -  annotator settings and their defaults. The released catalogues are
the runs in configs/annotate.json; each run changes only the settings it lists.
See semrbac/annotate/README.md for the meaning of each setting.

    python -m semrbac.annotate --list
    python -m semrbac.annotate --run azure aws
"""

import os

from semrbac.shared import DATA_DIR, OUTPUT_ROOT, Settings, check_backend, check_files_exist, load_runs

TIER_METHODS = ("quantile", "fixed")


class Config(Settings):
    """All annotator settings and their defaults; the runs in configs/annotate.json change some of them."""
    COMPONENT = "annotate"

    def __init__(self):
        self.RUN_NAME = "defaults"

        # --- Role catalogue to annotate ---
        # PERMISSIONS_FILE : role, permission, description   (one row per role-permission pair)
        # ROLES_FILE       : role, role description           (optional; needed for purpose alignment)
        # USERS_FILE       : user, role(s)                    (optional; adds holder counts)
        self.DATASET_NAME = "Azure"
        self.PERMISSIONS_FILE = os.path.join(DATA_DIR, "azure", "Azure_Permission_Assignment.csv")
        self.ROLES_FILE = os.path.join(DATA_DIR, "azure", "Azure_Roles_Description.csv")
        self.USERS_FILE = None

        # --- Embedding of descriptions ---
        self.EMBEDDING_BACKEND = "sbert"
        self.EMBEDDING_MODEL = "all-MiniLM-L6-v2"

        # --- Tiers (HIGH / MID / LOW) ---
        # "quantile" : cut at the TIER_QUANTILES of this catalogue (top third = HIGH, ...).
        #              Works with any embedding model; the cut values used are saved.
        # "fixed"    : cut at the fixed scores below.
        self.TIER_METHOD = "quantile"
        self.TIER_QUANTILES = [0.33, 0.67]
        self.COHESION_CUTOFFS = {"HIGH": 0.5, "MID": 0.3}     # used only with "fixed"
        self.ALIGNMENT_CUTOFFS = {"HIGH": 0.5, "MID": 0.3}    # used only with "fixed"

        # --- Auditor flags ---
        self.BROAD_MIN_PERMISSIONS = 20     # "broad" = at least this many permissions AND LOW cohesion
        self.OFF_PURPOSE_EXAMPLES = 3       # least-aligned permissions listed per role

        # --- Output ---
        self.OUTPUT_DIR = os.path.join(OUTPUT_ROOT, "annotate")

    def validate(self):
        if self.TIER_METHOD not in TIER_METHODS:
            raise ValueError(f"TIER_METHOD must be one of {TIER_METHODS}")
        check_backend(self.EMBEDDING_BACKEND)
        check_files_exist(self.PERMISSIONS_FILE, self.ROLES_FILE, self.USERS_FILE)


def own_catalogue(permissions, roles=None, users=None, name="custom"):
    """Settings for a catalogue that is not in configs/annotate.json (the defaults, with these files)."""
    config = Config().update(DATASET_NAME=name, PERMISSIONS_FILE=permissions, ROLES_FILE=roles, USERS_FILE=users)
    config.RUN_NAME = name
    config.validate()
    return config


# The released catalogues, from configs/annotate.json.
RUNS = load_runs("annotate")
DEFAULT_RUN = "azure"
