"""
================================================================================
data.py  -  shared helpers

Small shared helpers:

  1. Settings      JSON config files (configs/**.json) -> settings object
  2. CSV readers   role catalogues for the annotator (any platform: Azure, AWS, ...)
  3. embed_texts   description text -> vectors, for the annotator

The miner, the baselines and the evaluation do NOT load data here: they use
semrbac.miner.common.load_data and generate_permission_vectors in
semrbac.miner.embeddings.

Column names used by the readers:
    users        : User, Role               (one row per user-role pair)
    permissions  : Role, Permission, description
================================================================================
"""

import json
import os
import re
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

# --- Repository-relative locations (work from any current directory) ---
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DATA_DIR = os.path.join(REPO_ROOT, "data")
AZURE_DIR = os.path.join(DATA_DIR, "azure")
# Fresh runs write here (git-ignored).
OUTPUT_ROOT = os.environ.get("SEMRBAC_OUTPUT_DIR", os.path.join(REPO_ROOT, "outputs"))

EMBEDDING_BACKENDS = ("sbert", "gensim", "tfidf")


# =============================================================================
# 1. SETTINGS FROM JSON CONFIG FILES
# =============================================================================

class Settings:
    """Base class for the settings of every component.

    Subclasses set their defaults in __init__ (UPPERCASE attributes) and may
    override validate(). A JSON file then overrides any default:

      * keys are attribute names, e.g. "NUM_CLUSTERS"
      * "extends": "base.json" loads another file first
      * keys starting with "_" are comments
      * relative paths in *_FILE / *_DIR keys are resolved from the repository root
      * the run is named after the file (CONFIG_NAME)
    """
    COMPONENT = "settings"

    def load_json(self, path):
        path = path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)
        self._apply(path)
        self.CONFIG_NAME = os.path.splitext(os.path.basename(path))[0]
        self.validate()
        return self

    def _apply(self, path):
        with open(path, encoding="utf-8") as f:
            values = json.load(f)
        parent = values.pop("extends", None)
        if parent:
            self._apply(os.path.join(os.path.dirname(path), parent))
        for key, value in values.items():
            if key.startswith("_"):
                continue
            if not hasattr(self, key):
                raise KeyError(f"Unknown {self.COMPONENT} setting '{key}' in {path}")
            if isinstance(value, str) and key.endswith(("_FILE", "_DIR")) and not os.path.isabs(value):
                value = os.path.join(REPO_ROOT, value)
            setattr(self, key, value)

    def validate(self):
        """Fails early with a clear message instead of deep inside a run."""

    def to_dict(self):
        """All settings, for saving next to the results."""
        return {k: v for k, v in vars(self).items() if k.isupper()}


def check_files_exist(*paths):
    for path in paths:
        if path is not None and not os.path.exists(path):
            raise FileNotFoundError(path)


def check_backend(backend):
    if backend is not None and backend not in EMBEDDING_BACKENDS:
        raise ValueError(f"Unknown embedding backend '{backend}'; choose from {EMBEDDING_BACKENDS}")


def save_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, default=str)


# =============================================================================
# 2. ROLE CATALOGUE CSV FILES (annotator)
# =============================================================================

# Maps the column names in the released CSVs to the names used here.
USER_COLUMNS = {"UserPrincipalName": "User", "DirectoryRoles": "Role", "user_id": "User", "role": "Role"}
PERMISSION_COLUMNS = {"role": "Role", "permission(action)": "Permission", "permission": "Permission"}


def load_users(path) -> pd.DataFrame:
    """User-role pairs. Accepts roles packed into one comma-separated cell or one row per pair.
    Users with no role are dropped."""
    df = pd.read_csv(path).rename(columns=USER_COLUMNS)[["User", "Role"]]
    df["Role"] = df["Role"].fillna("").astype(str).str.split(",")
    df = df.explode("Role")
    df["Role"] = df["Role"].fillna("").astype(str).str.strip()
    empty = df["Role"].isin(["", "nan", "None"])
    return df[~empty].reset_index(drop=True)


def load_permissions(path) -> pd.DataFrame:
    """Role-permission pairs with the permission description."""
    df = pd.read_csv(path).rename(columns=PERMISSION_COLUMNS)
    return df[["Role", "Permission", "description"]]


def load_role_descriptions(path) -> Dict[str, str]:
    """Role -> description. Uses the first two columns, whatever they are called."""
    if path is None:
        return {}
    df = pd.read_csv(path).iloc[:, :2]
    df.columns = ["Role", "Description"]
    df = df.dropna()
    return dict(zip(df["Role"].astype(str).str.strip(), df["Description"].astype(str)))


def count_holders(users_file) -> Optional[Dict[str, int]]:
    """Role -> number of users holding it (None when there is no user file)."""
    if users_file is None:
        return None
    return load_users(users_file).groupby("Role")["User"].nunique().to_dict()


# =============================================================================
# 3. EMBEDDINGS FOR THE ANNOTATOR (description text -> vector)
# =============================================================================
#   sbert   : sentence-transformers model (e.g. all-MiniLM-L6-v2)
#   gensim  : pre-trained word vectors (GloVe, FastText, Word2Vec); a text is the
#             mean of its known word vectors, as in the notebooks
#   tfidf   : TF-IDF vectors; no download, for tests and quick runs
# Role and permission texts are embedded in one call, so (for TF-IDF) they share
# one vocabulary. Heavy libraries are imported only when their backend is used.

_NON_WORD = re.compile(r"[^a-z0-9\s]")
_MODEL_CACHE: Dict[tuple, object] = {}


def _sbert(texts, model_name):
    from sentence_transformers import SentenceTransformer
    if ("sbert", model_name) not in _MODEL_CACHE:
        print(f"  -> Loading SBERT model: {model_name}")
        _MODEL_CACHE[("sbert", model_name)] = SentenceTransformer(model_name)
    return np.asarray(_MODEL_CACHE[("sbert", model_name)].encode(list(texts)))


def _gensim(texts, model_name):
    import gensim.downloader as api
    if ("gensim", model_name) not in _MODEL_CACHE:
        print(f"  -> Loading gensim model: {model_name} (first run downloads it)")
        _MODEL_CACHE[("gensim", model_name)] = api.load(model_name)
    model = _MODEL_CACHE[("gensim", model_name)]
    rows = []
    for text in texts:
        words = _NON_WORD.sub("", str(text).lower()).split()
        vecs = [model[w] for w in words if w in model]
        rows.append(np.mean(vecs, axis=0) if vecs else np.zeros(model.vector_size))
    return np.vstack(rows)


def _tfidf(texts, model_name=None):
    from sklearn.feature_extraction.text import TfidfVectorizer
    return TfidfVectorizer().fit_transform([str(t) for t in texts]).toarray()


_BACKENDS = {"sbert": _sbert, "gensim": _gensim, "tfidf": _tfidf}


def embed_texts(texts: List[str], backend: str, model_name: Optional[str] = None) -> np.ndarray:
    """Embeds texts in one call (so, for TF-IDF, they share one vocabulary)."""
    check_backend(backend)
    return _BACKENDS[backend](list(texts), model_name)
