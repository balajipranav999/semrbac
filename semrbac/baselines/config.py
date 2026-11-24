"""
config.py  -  settings of the LLM baselines and their defaults. The two runs
of the paper are in configs/baselines.json; each run changes only the settings
it lists. See semrbac/baselines/README.md for each setting.

    python -m semrbac.baselines --list
    python -m semrbac.baselines --run llm llm_with_upa
"""

import os

from semrbac.miner.embeddings import EMBEDDINGS
from semrbac.baselines import BASELINES
from semrbac.shared import AZURE_DIR, OUTPUT_ROOT, Settings, check_files_exist, load_runs


class Config(Settings):
    COMPONENT = "baselines"

    def __init__(self):
        self.RUN_NAME = "defaults"
        self.BASELINE = "llm"                  # llm | llm_with_upa

        # --- Data (the same files as the miner) ---
        self.USERS_FILE = os.path.join(AZURE_DIR, "Azure_User_Assignment.csv")
        self.PERMISSIONS_FILE = os.path.join(AZURE_DIR, "Azure_Permission_Assignment.csv")

        # --- Language model ---
        self.LLM_BACKEND = "ollama"            # ollama | openai (reads OPENAI_API_KEY)
        self.LLM_MODEL = "llama3.1:8b"
        self.LLM_TEMPERATURE = 0.0
        self.LLM_SEED = 42
        self.LLM_CONTEXT_WINDOW = 32768        # tokens; Ollama only
        self.PLATFORM_NAME = ""                # optional, named in the prompt
        self.MAX_PERMISSIONS_PER_PROMPT = 150  # larger catalogues are split into batches

        # --- Evaluation (cohesion), as in the miner ---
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
        check_files_exist(self.USERS_FILE, self.PERMISSIONS_FILE)


# The named runs of the paper, from configs/baselines.json.
RUNS = load_runs("baselines")
DEFAULT_RUN = "llm"
