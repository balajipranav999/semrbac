"""
config.py  -  baseline settings and their defaults. The runs of the paper are
in configs/baselines.json; each run changes only the settings it lists.
See semrbac/baselines/README.md for the meaning of each setting.

    python -m semrbac.baselines --list
    python -m semrbac.baselines --run unmodified_sbert llm llm_with_upa
"""

import os

from semrbac.baselines import BASELINES
from semrbac.data import AZURE_DIR, OUTPUT_ROOT, Settings, check_files_exist, load_runs
from semrbac.miner import STRATEGIES
from semrbac.miner.embeddings import EMBEDDINGS


class Config(Settings):
    COMPONENT = "baselines"

    def __init__(self):
        self.RUN_NAME = "defaults"
        self.BASELINE = "unmodified"           # unmodified | llm | llm_with_upa

        # --- Data (the same files as the miner) ---
        self.USERS_FILE = os.path.join(AZURE_DIR, "Azure_User_Assignment.csv")
        self.PERMISSIONS_FILE = os.path.join(AZURE_DIR, "Azure_Permission_Assignment.csv")

        # --- Unmodified metric only (the same values as the miner) ---
        self.NUM_CLUSTERS = 5
        self.DELTA = 0.1
        self.STRATEGIES = ["standard", "global"]

        # --- Language model (llm, llm_with_upa only) ---
        self.LLM_BACKEND = "ollama"            # ollama | openai (reads OPENAI_API_KEY)
        self.LLM_MODEL = "llama3.1:8b"
        self.LLM_TEMPERATURE = 0.0
        self.LLM_SEED = 42
        self.LLM_CONTEXT_WINDOW = 32768        # tokens; Ollama only
        self.PLATFORM_NAME = ""                # optional, named in the prompt
        self.MAX_PERMISSIONS_PER_PROMPT = 150  # larger catalogues are split into batches

        # --- Embedding: clusters the permissions (unmodified) and scores cohesion (all) ---
        self.EMBEDDING = "sbert"

        self.OUTPUT_DIR = os.path.join(OUTPUT_ROOT, "baselines")

    def validate(self):
        if self.BASELINE not in BASELINES:
            raise ValueError(f"BASELINE must be one of {BASELINES}, got '{self.BASELINE}'")
        if self.EMBEDDING not in EMBEDDINGS:
            raise ValueError(f"EMBEDDING must be one of {EMBEDDINGS}, got '{self.EMBEDDING}'")
        if self.LLM_BACKEND not in ("ollama", "openai"):
            raise ValueError("LLM_BACKEND must be 'ollama' or 'openai'")
        if int(self.MAX_PERMISSIONS_PER_PROMPT) < 1:
            raise ValueError("MAX_PERMISSIONS_PER_PROMPT must be at least 1")
        bad = [s for s in self.STRATEGIES if s not in STRATEGIES]
        if bad:
            raise ValueError(f"Unknown strategies {bad}; choose from {STRATEGIES}")
        if not 0.0 <= float(self.DELTA) < 1.0:
            raise ValueError("DELTA must be between 0 and 1")
        check_files_exist(self.USERS_FILE, self.PERMISSIONS_FILE)

    def miner_config(self):
        """The miner settings of an unmodified-metric run: METRIC = unmodified, the rest from this run."""
        from semrbac.miner.config import Config as MinerConfig
        config = MinerConfig().update(
            USERS_FILE=self.USERS_FILE, PERMISSIONS_FILE=self.PERMISSIONS_FILE, EMBEDDING=self.EMBEDDING,
            METRIC="unmodified", NUM_CLUSTERS=self.NUM_CLUSTERS, DELTA=self.DELTA,
            STRATEGIES=list(self.STRATEGIES), OUTPUT_DIR=self.OUTPUT_DIR)
        config.RUN_NAME = self.RUN_NAME
        config.validate()
        return config


# The named runs of the paper, from configs/baselines.json.
RUNS = load_runs("baselines")
DEFAULT_RUN = "unmodified_sbert"
