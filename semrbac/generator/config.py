"""
================================================================================
config.py  -  every setting of the RBAC Role Permission Generator (role-permission) and its
              optional UA generator (synthetic users), with its default

The defaults run on the released Azure data. To use another platform, point
the *_FILE settings at your own CSVs (PLATFORM_NAME optionally names the
platform in the prompt). The web UI and
test.py change these settings at run time; main.py uses them as they are.

Generation and validation are separate:
  generation  (RBAC Role Permission Generator) reads ROLES_FILE and, if the strategy needs them,
              EXAMPLES_FILE and the knowledge base. It never reads the real
              permissions and never reads GROUND_TRUTH_FILE. Only
              PERMISSION_COUNT_MODE "per-role" with PERMISSION_COUNT_SOURCE
              "ground-truth" reads COUNTS_FILE: the number of permissions of
              each real role (role, count; no permissions), as in the
              original study.
  validation  (PA validation) reads the generated role map and GROUND_TRUTH_FILE.
  assignment  (UA generator) gives NUM_USERS users roles from the role map (UA)
              and builds their permissions (UPA = UA x PA). The result is
              compared with UA_REFERENCE_FILE, the Azure user-role assignment
              data.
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
FEW_SHOT_SELECTIONS = {
    "random": "Example roles drawn at random (seed RANDOM_SEED) from the other roles.",
    "random-unseeded": "Example roles drawn at random without a seed, so they change on every run (as in the "
                       "original study); the prompts saved with the drafts show which ones were used.",
    "similar": "The example roles whose descriptions are closest in meaning (Sentence-BERT) to the description "
               "of the role being generated.",
}
COUNT_MODES = {
    "auto": "The model decides the number of permissions a role needs (at most PERMISSION_COUNT_MAX).",
    "fixed": "Exactly PERMISSION_COUNT permissions per role.",
    "range": "Between PERMISSION_COUNT_MIN and PERMISSION_COUNT_MAX permissions per role.",
    "per-role": "Each role gets its own number, from PERMISSION_COUNT_SOURCE (roles without one: as in auto).",
}
COUNT_SOURCES = {
    "roles-file": "A count column in ROLES_FILE (e.g. role,description,count).",
    "ground-truth": "The number of real permissions of each role, from COUNTS_FILE (role, count; no "
                    "permissions), as in the original study.",
    "manual": "PERMISSION_COUNTS, given directly (the web UI does this).",
}

UA_METHODS = {
    "cluster": "Roles are grouped by similarity in meaning; each user draws roles guided by the groups.",
    "llm": "The language model assigns the roles to the users.",
    "random": "Each user draws roles uniformly at random, ignoring their meaning (baseline).",
}
UA_CLUSTER_MODES = {
    "spread": "A user's roles come from different groups first (as in the rbac-project prototype).",
    "cohesive": "A user's roles come from one group first, like one job area.",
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
        self.NUM_ROLES = 0                                  # 0 = all roles of ROLES_FILE (the web UI always uses 0)

        # --- Generation method ---
        self.GENERATION_STRATEGY = "rag-few-shot"          # one of STRATEGIES
        self.LLM_PROVIDER = "auto"                         # "auto" (from the model name) or one of PROVIDERS
        self.LLM_MODEL_NAME = "llama3.1:8b"                # auto: "gpt..." OpenAI, "gemini..." Gemini, else Ollama
        self.LLM_TEMPERATURE = 0.1
        self.LLM_MAX_TOKENS = 6144                         # Ollama: output cap (stops runaway answers)
        self.LLM_CONTEXT = 8192                            # Ollama: context window (prompt + answer)
        self.RANDOM_SEED = 42                              # which example roles are shown
        self.RESUME_DRAFTS = False                         # reuse the drafts of an interrupted run (same prompt)

        # --- Permissions per role ---
        self.PERMISSION_COUNT_MODE = "auto"                # one of COUNT_MODES
        self.PERMISSION_COUNT = 10                         # "fixed"
        self.PERMISSION_COUNT_MIN = 5                      # "range"
        self.PERMISSION_COUNT_MAX = 20                     # "range", and the cap for "auto"
        self.PERMISSION_COUNT_SOURCE = "roles-file"        # "per-role": one of COUNT_SOURCES
        self.PERMISSION_COUNTS = None                      # "per-role": {role: count}; if set, used as is
        # "per-role" from a file: counts above this are lowered to it (None = no cap). For catalogues whose
        # roles hold hundreds of permissions (AWS: up to 1,145), more than a model can list in one answer.
        self.PERMISSION_COUNT_CAP = None
        # "ground-truth" source: role, count. Only the number of real permissions of each role, taken from
        # the ground truth; the permissions themselves are not in this file.
        self.COUNTS_FILE = os.path.join(DATA_DIR, "Azure_Role_Permission_Counts.csv")

        # --- Few-shot examples (optional): role, permission description ---
        # Any role-permission CSV. The role being generated is never shown as its own example.
        # Azure_Example_Roles.csv has the same rows as the ground truth (Azure_Permission_Assignment.csv),
        # kept as its own file so the examples can be replaced without touching the ground truth.
        self.EXAMPLES_FILE = os.path.join(DATA_DIR, "Azure_Example_Roles.csv")
        self.FEW_SHOT_ROLES = 2                            # example roles per prompt
        self.FEW_SHOT_PERMISSIONS = 3                      # permissions shown per example role
        self.FEW_SHOT_SELECTION = "random"                 # one of FEW_SHOT_SELECTIONS

        # --- Knowledge base (optional, for RAG) ---
        self.KB_SOURCE_FILE = os.path.join(KB_DIR, "entra_resource_actions.csv")   # PDF or CSV catalogue
        self.KB_MODE = "auto"                              # "permissions", "text" or "auto"
        self.KB_PAGES = None                               # e.g. "1-336"; None = all pages
        self.KB_CHUNK_SIZE = 5                             # "text" mode: sentences per chunk
        self.KB_CHUNK_OVERLAP = 2                          # "text" mode: sentences shared by neighbouring chunks
        self.KNOWLEDGE_BASE_CHUNKS = os.path.join(KB_DIR, "entra_actions_chunks.json")
        self.KNOWLEDGE_BASE_EMBEDDINGS = os.path.join(KB_DIR, "entra_actions_embeddings.npy")
        # CSV catalogue: a column put before each entry when it is embedded ("dynamodb: Grants ..."); None = text only
        self.KB_CONTEXT_COLUMN = None
        self.RAG_TOP_K = 25                                # knowledge-base entries per prompt
        # What the knowledge base is searched with: "description" (the role description) or
        # "name+description" ("AmazonDynamoDBFullAccess: Provides full access to ...").
        self.RAG_QUERY = "description"

        # --- Namespace (de-duplication and standardisation) ---
        self.SBERT_MODEL_NAME = "all-MiniLM-L6-v2"
        self.DEDUPLICATION_THRESHOLD = 0.85

        # --- Validation (needs the ground truth) ---
        self.GROUND_TRUTH_FILE = os.path.join(DATA_DIR, "Azure_Permission_Assignment.csv")  # role, permission description
        self.TOP_N_KEYWORDS = 50
        self.MATCH_THRESHOLD = 0.7                         # a pair counts for the match scores at this similarity
        self.REPORT_HIGHLIGHT_THRESHOLD = 0.6

        # --- User assignment (UA) of the generated roles ---
        self.NUM_USERS = 671                               # synthetic users; 671 Azure users hold a role
        self.MIN_ROLES_PER_USER = 1
        self.MAX_ROLES_PER_USER = 3
        self.UA_METHOD = "cluster"                         # one of UA_METHODS
        self.UA_CLUSTER_MODE = "spread"                    # "cluster": one of UA_CLUSTER_MODES
        self.UA_NUM_CLUSTERS = 0                           # "cluster": role groups; 0 = Affinity Propagation decides
        self.UA_COVER_ALL_ROLES = True                     # every role goes to at least one user (if the limits allow)
        self.UA_LLM_BATCH_SIZE = 25                        # "llm": users per prompt
        self.UA_PROMPT_PERMISSIONS = 10                    # "llm": permissions shown per role; 0 = all
        # Azure user-role assignment data (UserPrincipalName, DirectoryRoles), for the comparison.
        self.UA_REFERENCE_FILE = os.path.join(DATA_DIR, "Azure_User_Assignment.csv")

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

    @property
    def ASSIGNMENT_DIR(self):
        return os.path.join(self.OUTPUT_DIR, "assignment")

    @property
    def USER_ASSIGNMENT_FILE(self):
        """UserPrincipalName, DirectoryRoles: the format of data/azure/Azure_User_Assignment.csv."""
        return os.path.join(self.ASSIGNMENT_DIR, "user_assignment.csv")

    @property
    def UA_MATRIX_FILE(self):
        return os.path.join(self.ASSIGNMENT_DIR, "ua_matrix.csv")

    @property
    def PERMISSION_ASSIGNMENT_FILE(self):
        """role, permission(action), description: the format of data/azure/Azure_Permission_Assignment.csv."""
        return os.path.join(self.ASSIGNMENT_DIR, "permission_assignment.csv")

    @property
    def UPA_FILE(self):
        return os.path.join(self.ASSIGNMENT_DIR, "user_permission_assignment.csv")

    @property
    def ROLE_SIMILARITY_FILE(self):
        return os.path.join(self.ASSIGNMENT_DIR, "role_similarity.csv")

    @property
    def ROLE_CLUSTERS_FILE(self):
        return os.path.join(self.ASSIGNMENT_DIR, "role_clusters.csv")

    @property
    def ASSIGNMENT_SUMMARY_FILE(self):
        return os.path.join(self.ASSIGNMENT_DIR, "assignment_summary.json")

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
        if self.uses_examples and self.FEW_SHOT_SELECTION not in FEW_SHOT_SELECTIONS:
            raise ValueError(f"FEW_SHOT_SELECTION must be one of {list(FEW_SHOT_SELECTIONS)}")
        if self.uses_examples and not (self.EXAMPLES_FILE and os.path.exists(self.EXAMPLES_FILE)):
            raise ValueError(f"The '{self.GENERATION_STRATEGY}' strategy needs EXAMPLES_FILE (role-permission CSV).")

    def validate_assignment(self):
        if self.UA_METHOD not in UA_METHODS:
            raise ValueError(f"UA_METHOD must be one of {list(UA_METHODS)}")
        if self.UA_METHOD == "cluster" and self.UA_CLUSTER_MODE not in UA_CLUSTER_MODES:
            raise ValueError(f"UA_CLUSTER_MODE must be one of {list(UA_CLUSTER_MODES)}")
        if int(self.NUM_USERS) < 1:
            raise ValueError("NUM_USERS must be at least 1")
        if not 0 <= int(self.MIN_ROLES_PER_USER) <= int(self.MAX_ROLES_PER_USER) or int(self.MAX_ROLES_PER_USER) < 1:
            raise ValueError("Need 0 <= MIN_ROLES_PER_USER <= MAX_ROLES_PER_USER and MAX_ROLES_PER_USER >= 1")
        if int(self.UA_NUM_CLUSTERS) < 0 or int(self.UA_LLM_BATCH_SIZE) < 1:
            raise ValueError("UA_NUM_CLUSTERS must be >= 0 and UA_LLM_BATCH_SIZE >= 1")

    def assignment_settings(self):
        """The settings that shape the user assignment, saved next to it."""
        keys = ["NUM_USERS", "MIN_ROLES_PER_USER", "MAX_ROLES_PER_USER", "UA_METHOD", "UA_COVER_ALL_ROLES",
                "RANDOM_SEED", "SBERT_MODEL_NAME"]
        if self.UA_METHOD == "cluster":
            keys += ["UA_CLUSTER_MODE", "UA_NUM_CLUSTERS"]
        elif self.UA_METHOD == "llm":
            keys += ["LLM_PROVIDER", "LLM_MODEL_NAME", "LLM_TEMPERATURE", "LLM_CONTEXT", "UA_LLM_BATCH_SIZE",
                     "UA_PROMPT_PERMISSIONS", "PLATFORM_NAME"]
        return {k: getattr(self, k) for k in keys}

    def generation_settings(self):
        """The settings that shape the generated roles, saved next to them."""
        keys = ["PLATFORM_NAME", "ROLES_FILE", "NUM_ROLES", "GENERATION_STRATEGY", "LLM_PROVIDER", "LLM_MODEL_NAME",
                "LLM_TEMPERATURE", "LLM_MAX_TOKENS", "LLM_CONTEXT", "RANDOM_SEED", "PERMISSION_COUNT_MODE",
                "PERMISSION_COUNT", "PERMISSION_COUNT_MIN", "PERMISSION_COUNT_MAX", "SBERT_MODEL_NAME", "DEDUPLICATION_THRESHOLD"]
        if self.PERMISSION_COUNT_MODE == "per-role":
            keys += ["PERMISSION_COUNT_SOURCE", "PERMISSION_COUNTS"]
            if self.PERMISSION_COUNT_CAP:
                keys.append("PERMISSION_COUNT_CAP")
            if self.uses_ground_truth_counts:
                keys.append("COUNTS_FILE")
        if self.uses_examples:
            keys += ["EXAMPLES_FILE", "FEW_SHOT_ROLES", "FEW_SHOT_PERMISSIONS", "FEW_SHOT_SELECTION"]
        if self.uses_knowledge_base:
            keys += ["KNOWLEDGE_BASE_CHUNKS", "RAG_TOP_K"]
            if self.KB_CONTEXT_COLUMN:
                keys.append("KB_CONTEXT_COLUMN")
            if self.RAG_QUERY != "description":
                keys.append("RAG_QUERY")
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
