"""
================================================================================
config.py  -  every setting of the role generator, with its default

The defaults run on the released Azure data. To use another platform, point
the *_FILE settings at your own CSVs (PLATFORM_NAME optionally names the
platform in the prompt). The web UI and
test.py change these settings at run time; main.py uses them as they are.

Generation and validation are separate:
  generation  reads ROLES_FILE and, if the strategy needs them, EXAMPLES_FILE
              and the knowledge base. It never reads the real permissions. Only
              PERMISSION_COUNT_MODE "per-role" with PERMISSION_COUNT_SOURCE
              "ground-truth" reads the number of permissions of each role from
              GROUND_TRUTH_FILE, as in the original study.
  validation  reads the generated role map and GROUND_TRUTH_FILE.
================================================================================
"""

import os

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DATA_DIR = os.path.join(REPO_ROOT, "data", "azure")
KB_DIR = os.path.join(DATA_DIR, "knowledge_base")
OUTPUT_DIR = os.path.join(REPO_ROOT, "outputs", "generator")

STRATEGIES = {
    "zero-shot": "Role name and description only.",
    "few-shot": "Adds a few example roles (from EXAMPLES_FILE) to show the expected style.",
    "rag": "Adds the knowledge-base permissions closest to the role description.",
    "rag-few-shot": "Both: example roles and knowledge-base permissions.",
}
COUNT_MODES = {
    "auto": "The model decides the number of permissions a role needs (at most PERMISSION_COUNT_MAX).",
    "fixed": "Exactly PERMISSION_COUNT permissions per role.",
    "range": "Between PERMISSION_COUNT_MIN and PERMISSION_COUNT_MAX permissions per role.",
    "per-role": "Each role gets its own number, from PERMISSION_COUNT_SOURCE (roles without one: as in auto).",
}
COUNT_SOURCES = {
    "roles-file": "A count column in ROLES_FILE (e.g. role,description,count).",
    "ground-truth": "The number of real permissions of each role in GROUND_TRUTH_FILE (counts only), "
                    "as in the original study.",
    "manual": "PERMISSION_COUNTS, given directly (the web UI does this).",
}

# Back-end -> (default model, environment variable holding the API key)
PROVIDERS = {
    "ollama": ("llama3.1:8b", None),
    "openai": ("gpt-4o-mini", "OPENAI_API_KEY"),
    "gemini": ("gemini-2.5-flash", "GEMINI_API_KEY"),
}


class Config:
    def __init__(self):
        # --- Roles to generate ---
        self.PLATFORM_NAME = ""                             # optional, e.g. "AWS IAM"; named in the prompt
        self.ROLES_FILE = os.path.join(DATA_DIR, "Azure_Roles_Description.csv")  # role name, description[, count]
        self.NUM_ROLES = 10                                 # first N roles of ROLES_FILE; 0 = all

        # --- Generation method ---
        self.GENERATION_STRATEGY = "rag-few-shot"          # one of STRATEGIES
        self.LLM_PROVIDER = "auto"                         # "auto" (from the model name) or one of PROVIDERS
        self.LLM_MODEL_NAME = "llama3.1:8b"                # auto: "gpt..." OpenAI, "gemini..." Gemini, else Ollama
        self.LLM_TEMPERATURE = 0.1
        self.LLM_MAX_TOKENS = 6144                         # Ollama: output cap (stops runaway answers)
        self.LLM_CONTEXT = 8192                            # Ollama: context window (prompt + answer)
        self.RANDOM_SEED = 42                              # which example roles are shown

        # --- Permissions per role ---
        self.PERMISSION_COUNT_MODE = "auto"                # one of COUNT_MODES
        self.PERMISSION_COUNT = 10                         # "fixed"
        self.PERMISSION_COUNT_MIN = 5                      # "range"
        self.PERMISSION_COUNT_MAX = 20                     # "range", and the cap for "auto"
        self.PERMISSION_COUNT_SOURCE = "roles-file"        # "per-role": one of COUNT_SOURCES
        self.PERMISSION_COUNTS = None                      # "per-role": {role: count}; if set, used as is

        # --- Few-shot examples (optional): role, permission description ---
        # Any role-permission CSV. The role being generated is never shown as its own example.
        self.EXAMPLES_FILE = os.path.join(DATA_DIR, "Azure_Permission_Assignment.csv")
        self.FEW_SHOT_ROLES = 2                            # example roles per prompt
        self.FEW_SHOT_PERMISSIONS = 3                      # permissions shown per example role

        # --- Knowledge base (optional, for RAG) ---
        self.KB_SOURCE_FILE = os.path.join(KB_DIR, "entra_resource_actions.csv")   # PDF or CSV catalogue
        self.KB_MODE = "auto"                              # "permissions", "text" or "auto"
        self.KB_PAGES = None                               # e.g. "1-336"; None = all pages
        self.KB_CHUNK_SIZE = 5                             # "text" mode: sentences per chunk
        self.KB_CHUNK_OVERLAP = 2                          # "text" mode: sentences shared by neighbouring chunks
        self.KNOWLEDGE_BASE_CHUNKS = os.path.join(KB_DIR, "entra_actions_chunks.json")
        self.KNOWLEDGE_BASE_EMBEDDINGS = os.path.join(KB_DIR, "entra_actions_embeddings.npy")
        self.RAG_TOP_K = 25                                # knowledge-base entries per prompt

        # --- Namespace (de-duplication and standardisation) ---
        self.SBERT_MODEL_NAME = "all-MiniLM-L6-v2"
        self.DEDUPLICATION_THRESHOLD = 0.85

        # --- Validation (needs the ground truth) ---
        self.GROUND_TRUTH_FILE = os.path.join(DATA_DIR, "Azure_Permission_Assignment.csv")  # role, permission description
        self.TOP_N_KEYWORDS = 50
        self.MATCH_THRESHOLD = 0.7                         # a pair counts for the match scores at this similarity
        self.REPORT_HIGHLIGHT_THRESHOLD = 0.6

        # --- Outputs ---
        self.OUTPUT_DIR = OUTPUT_DIR
        self._custom_validation_json = None
        self._custom_validation_pdf = None

    # --- Output paths (follow OUTPUT_DIR) ---

    @property
    def DRAFT_PERMISSIONS_DIR(self):
        return os.path.join(self.OUTPUT_DIR, "drafts")

    @property
    def CANONICAL_NAMESPACE_FILE(self):
        return os.path.join(self.OUTPUT_DIR, "canonical_permission_namespace.csv")

    @property
    def FINAL_ROLE_PERMISSION_MAP_FILE(self):
        return os.path.join(self.OUTPUT_DIR, "final_role_permission_map.json")

    @property
    def GENERATION_SETTINGS_FILE(self):
        return os.path.join(self.OUTPUT_DIR, "generation_settings.json")

    @property
    def UPLOAD_DIR(self):
        return os.path.join(self.OUTPUT_DIR, "uploads")

    @property
    def VALIDATION_RESULTS_JSON(self):
        return self._custom_validation_json or os.path.join(
            self.OUTPUT_DIR, f"validation_results_{self.GENERATION_STRATEGY}.json")

    @VALIDATION_RESULTS_JSON.setter
    def VALIDATION_RESULTS_JSON(self, value):
        self._custom_validation_json = value

    @property
    def VALIDATION_REPORT_PDF(self):
        return self._custom_validation_pdf or os.path.join(
            self.OUTPUT_DIR, f"validation_report_{self.GENERATION_STRATEGY}.pdf")

    @VALIDATION_REPORT_PDF.setter
    def VALIDATION_REPORT_PDF(self, value):
        self._custom_validation_pdf = value

    # --- Helpers ---

    @property
    def uses_examples(self):
        return "few-shot" in self.GENERATION_STRATEGY

    @property
    def uses_knowledge_base(self):
        return self.GENERATION_STRATEGY.startswith("rag")

    def validate(self):
        if self.LLM_PROVIDER != "auto" and self.LLM_PROVIDER not in PROVIDERS:
            raise ValueError(f"LLM_PROVIDER must be 'auto' or one of {list(PROVIDERS)}")
        if self.GENERATION_STRATEGY not in STRATEGIES:
            raise ValueError(f"GENERATION_STRATEGY must be one of {list(STRATEGIES)}")
        if self.PERMISSION_COUNT_MODE not in COUNT_MODES:
            raise ValueError(f"PERMISSION_COUNT_MODE must be one of {list(COUNT_MODES)}")
        if self.PERMISSION_COUNT_MODE == "range" and self.PERMISSION_COUNT_MIN > self.PERMISSION_COUNT_MAX:
            raise ValueError("PERMISSION_COUNT_MIN must not be larger than PERMISSION_COUNT_MAX")
        if self.PERMISSION_COUNT_MODE == "per-role" and self.PERMISSION_COUNT_SOURCE not in COUNT_SOURCES:
            raise ValueError(f"PERMISSION_COUNT_SOURCE must be one of {list(COUNT_SOURCES)}")
        if self.uses_examples and not (self.EXAMPLES_FILE and os.path.exists(self.EXAMPLES_FILE)):
            raise ValueError(f"The '{self.GENERATION_STRATEGY}' strategy needs EXAMPLES_FILE (role-permission CSV).")

    def generation_settings(self):
        """The settings that shape the generated roles, saved next to them."""
        keys = ["PLATFORM_NAME", "ROLES_FILE", "NUM_ROLES", "GENERATION_STRATEGY", "LLM_PROVIDER", "LLM_MODEL_NAME",
                "LLM_TEMPERATURE", "LLM_MAX_TOKENS", "LLM_CONTEXT", "RANDOM_SEED", "PERMISSION_COUNT_MODE",
                "PERMISSION_COUNT", "PERMISSION_COUNT_MIN", "PERMISSION_COUNT_MAX", "SBERT_MODEL_NAME", "DEDUPLICATION_THRESHOLD"]
        if self.PERMISSION_COUNT_MODE == "per-role":
            keys += ["PERMISSION_COUNT_SOURCE", "PERMISSION_COUNTS"]
        if self.uses_examples:
            keys += ["EXAMPLES_FILE", "FEW_SHOT_ROLES", "FEW_SHOT_PERMISSIONS"]
        if self.uses_knowledge_base:
            keys += ["KNOWLEDGE_BASE_CHUNKS", "RAG_TOP_K"]
        settings = {k: getattr(self, k) for k in keys}
        settings["USES_GROUND_TRUTH_COUNTS"] = self.uses_ground_truth_counts
        return settings

    @property
    def uses_ground_truth_counts(self):
        return self.PERMISSION_COUNT_MODE == "per-role" and self.PERMISSION_COUNT_SOURCE == "ground-truth"

    def ensure_output_dirs(self):
        os.makedirs(self.DRAFT_PERMISSIONS_DIR, exist_ok=True)


# The shared instance used by main.py and test.py.
config = Config()
