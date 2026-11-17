"""
================================================================================
config.py  -  baseline settings

All baseline settings. Every setting has a default below; a JSON file in
configs/baselines/ overrides any of them:

    python -m semrbac.baselines --config configs/baselines/boolean.json
================================================================================
"""

import os

from semrbac.baselines import BASELINES
from semrbac.data import AZURE_DIR, OUTPUT_ROOT, Settings, check_files_exist
from semrbac.miner.embeddings import EMBEDDINGS

LLM_BACKENDS = ("ollama", "openai")


class Config(Settings):
    COMPONENT = "baselines"

    def __init__(self):
        self.CONFIG_NAME = "defaults"
        self.BASELINE = "syntactic"            # one of: syntactic, boolean, llm, llm_upa

        # --- Input data (same files as the miner) ---
        self.USERS_FILE = os.path.join(AZURE_DIR, "Azure_User_Assignment.csv")
        self.PERMISSIONS_FILE = os.path.join(AZURE_DIR, "Azure_Permission_Assignment.csv")

        # --- Syntactic: coverage-only delta_approx_rmp on the whole UPA ---
        self.DELTA = 0.1                       # stop at (1 - DELTA) coverage

        # --- Boolean ---
        self.BOOLEAN_THRESHOLD = 0.8           # tau: keep j in the candidate of i if most holders of i also hold j
        self.BOOLEAN_BONUS = 1.0               # reward for each held pair a role covers
        self.BOOLEAN_PENALTY = 1.0             # cost of each pair a role adds that was not there
        self.MAX_ROLES = 200                   # stop earlier when no role improves the cover

        # --- LLM and LLM-with-UPA ---
        self.LLM_BACKEND = "ollama"            # "ollama" (local) or "openai" (key in OPENAI_API_KEY)
        self.LLM_MODEL = "llama3.1:8b"
        self.LLM_TEMPERATURE = 0.0
        self.LLM_SEED = 42
        self.LLM_CONTEXT_WINDOW = 32768        # Ollama only (its default of 2048 tokens is too short)
        self.PLATFORM_NAME = "Microsoft Azure"
        self.MAX_PERMISSIONS_PER_PROMPT = 150  # larger catalogues are split into batches by permission name
        self.REPLAY_DIR = None                 # folder with saved responses: re-score them without calling an LLM
        # A user gets an LLM role when they hold at least this share of its permissions.
        # 1.0 = all of them (never adds access); lower values allow false positives.
        self.ASSIGNMENT_MIN_OVERLAP = 1.0

        # --- Evaluation (same as the miner) ---
        self.EMBEDDING = "sbert"               # only used to measure cohesion: sbert | glove | fasttext | word2vec | tfidf

        self.OUTPUT_DIR = os.path.join(OUTPUT_ROOT, "baselines")

    def validate(self):
        if self.BASELINE not in BASELINES:
            raise ValueError(f"BASELINE must be one of {BASELINES}, got '{self.BASELINE}'")
        if self.LLM_BACKEND not in LLM_BACKENDS:
            raise ValueError(f"LLM_BACKEND must be one of {LLM_BACKENDS}")
        if self.EMBEDDING not in EMBEDDINGS:
            raise ValueError(f"EMBEDDING must be one of {EMBEDDINGS}, got '{self.EMBEDDING}'")
        if not 0.0 <= float(self.DELTA) < 1.0:
            raise ValueError("DELTA must be between 0 and 1")
        if not 0.0 < self.ASSIGNMENT_MIN_OVERLAP <= 1.0:
            raise ValueError("ASSIGNMENT_MIN_OVERLAP must be in (0, 1]")
        if not 0.0 < self.BOOLEAN_THRESHOLD <= 1.0:
            raise ValueError("BOOLEAN_THRESHOLD must be in (0, 1]")
        check_files_exist(self.USERS_FILE, self.PERMISSIONS_FILE, self.REPLAY_DIR)
