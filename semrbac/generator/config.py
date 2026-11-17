"""
================================================================================
config.py

Central configuration for all pipelines.
All file paths, model names, and pipeline settings are defined here.
================================================================================
"""

import os
import nltk
from nltk.corpus import stopwords

# Inputs are read from data/azure/ and outputs are written to outputs/generator/.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DATA_DIR = os.path.join(REPO_ROOT, "data", "azure")
KB_DIR = os.path.join(DATA_DIR, "knowledge_base")
OUTPUT_DIR = os.path.join(REPO_ROOT, "outputs", "generator")

class Config:
    """
    Central configuration class.
    Settings here are the *defaults* and can be overridden by the UI or Experiment Runner.
    """
    def __init__(self):
        # --- Strategy Selection ---
        self.GENERATION_STRATEGY = 'rag-few-shot'

        # --- Model Configuration ---
        self.LLM_MODEL_NAME = 'llama3.1:8b'
        self.SBERT_MODEL_NAME = 'all-MiniLM-L6-v2'

        # --- Ground Truth Files ---
        self.ROLES_DESCRIPTION_FILE = os.path.join(DATA_DIR, "Azure_Roles_Description.csv")
        self.PERMISSION_ASSIGNMENT_FILE = os.path.join(DATA_DIR, "Azure_Permission_Assignment.csv")

        # --- RAG Knowledge Base Files ---
        self.PDF_SOURCE_FILE = os.path.join(KB_DIR, "graph-api.pdf")
        self.KB_CHUNK_SIZE = 5
        self.KB_CHUNK_OVERLAP = 2
        self.KNOWLEDGE_BASE_CHUNKS = os.path.join(KB_DIR, "knowledge_base_chunks.json")
        self.KNOWLEDGE_BASE_EMBEDDINGS = os.path.join(KB_DIR, "knowledge_base_embeddings.npy")

        # --- Namespace Pipeline Settings ---
        self.NUM_ROLES_FOR_NAMESPACE = 10
        self.DEDUPLICATION_THRESHOLD = 0.85

        # --- Report Generator Settings ---
        self.REPORT_HIGHLIGHT_THRESHOLD = 0.6

        # --- Output File Paths (Static) ---
        self.DRAFT_PERMISSIONS_DIR = os.path.join(OUTPUT_DIR, "generated_role_permissions")
        self.CANONICAL_NAMESPACE_FILE = os.path.join(OUTPUT_DIR, "canonical_permission_namespace.csv")
        self.FINAL_ROLE_PERMISSION_MAP_FILE = os.path.join(OUTPUT_DIR, "final_role_permission_map.json")
        self.UPLOAD_DIR = os.path.join(OUTPUT_DIR, "uploads")  # where app.py saves uploaded files

        # --- Advanced Metrics Settings ---
        self.TOP_N_KEYWORDS = 50

        # --- Private variables for overrides ---
        self._custom_validation_json = None
        self._custom_validation_pdf = None

        # --- Class-level initialization ---
        self._setup_directories()
        self.STOP_WORDS = self._load_stopwords()

    # --- DYNAMIC PROPERTIES WITH SETTERS ---

    @property
    def VALIDATION_RESULTS_JSON(self):
        """Returns the override path if set, otherwise the default dynamic path."""
        if self._custom_validation_json:
            return self._custom_validation_json
        return os.path.join(OUTPUT_DIR, f"validation_results_{self.GENERATION_STRATEGY}.json")

    @VALIDATION_RESULTS_JSON.setter
    def VALIDATION_RESULTS_JSON(self, value):
        """Allows test.py to override the path."""
        self._custom_validation_json = value

    @property
    def VALIDATION_REPORT_PDF(self):
        """Returns the override path if set, otherwise the default dynamic path."""
        if self._custom_validation_pdf:
            return self._custom_validation_pdf
        return os.path.join(OUTPUT_DIR, f"validation_report_{self.GENERATION_STRATEGY}.pdf")

    @VALIDATION_REPORT_PDF.setter
    def VALIDATION_REPORT_PDF(self, value):
        """Allows overriding the report PDF path."""
        self._custom_validation_pdf = value

    # --- SETUP HELPERS ---

    def _setup_directories(self):
        """Ensures all necessary output directories exist."""
        os.makedirs(self.DRAFT_PERMISSIONS_DIR, exist_ok=True)
        # We don't print here to keep logs clean during imports

    def _load_stopwords(self):
        """Downloads and loads NLTK stopwords."""
        try:
            nltk.data.find('corpora/stopwords')
        except nltk.downloader.DownloadError:
            print("Downloading NLTK 'stopwords'...")
            nltk.download('stopwords')

        try:
            nltk.data.find('tokenizers/punkt')
        except nltk.downloader.DownloadError:
            print("Downloading NLTK 'punkt' model...")
            nltk.download('punkt')

        return list(stopwords.words('english'))

# We export the single, shared instance of the config
config = Config()