"""
================================================================================
shared.py  -  helpers shared by the miner, the baselines, the evaluation and
              the annotator (not used by the generator, which
              has its own generator/utils_data.py)

Small shared helpers:

  1. Settings      base class of every component's Config; named runs from configs/<component>.json
  2. CSV readers   role catalogues for the annotator (any platform: Azure, AWS, ...)
  3. embed_texts   description text -> vectors, for the annotator

The miner and the evaluation do NOT load data here: they use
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
# The Azure user-role file is not public (available on request); see the README next to it.
AZURE_USERS_FILE = os.path.join(AZURE_DIR, "Azure_User_Assignment.csv")
AZURE_USERS_README = "data/azure/Azure_User_Assignment.README.md"
CONFIG_DIR = os.path.join(REPO_ROOT, "configs")
# Fresh runs write here (git-ignored).
OUTPUT_ROOT = os.environ.get("SEMRBAC_OUTPUT_DIR", os.path.join(REPO_ROOT, "outputs"))

EMBEDDING_BACKENDS = ("sbert", "gensim", "tfidf")


# =============================================================================
# 1. SETTINGS AND NAMED RUNS
# =============================================================================

class Settings:
    """Base class for the settings of every component.

    Each component has a Config class (UPPERCASE attributes = settings, with the
    paper's values as defaults) and one JSON file of named runs,
    configs/<component>.json. A run is a name, a one-line "about", and the
    settings that differ from the defaults:

        "modified_glove": {"about": "...", "METRIC": "modified", "EMBEDDING": "glove"}

    The command line takes run names (--run modified_glove); the results go to
    OUTPUT_DIR/<run name>/, with every setting used saved as config.json.
    """
    COMPONENT = "settings"

    def update(self, **values):
        """Sets settings by name; a misspelt name stops with an error."""
        for key, value in values.items():
            if not hasattr(self, key):
                raise KeyError(f"Unknown {self.COMPONENT} setting '{key}'")
            setattr(self, key, value)
        return self

    @classmethod
    def for_run(cls, runs, name):
        """The settings of one named run, checked."""
        if name not in runs:
            raise KeyError(f"Unknown {cls.COMPONENT} run '{name}'; choose from: {', '.join(runs)}")
        settings = {k: v for k, v in runs[name].items() if k != "about"}
        config = cls().update(**settings)
        config.RUN_NAME = name
        config.validate()
        return config

    def validate(self):
        """Fails early with a clear message instead of deep inside a run."""

    def to_dict(self):
        """All settings, for saving next to the results."""
        return {k: v for k, v in vars(self).items() if k.isupper()}


def load_runs(component):
    """The named runs in configs/<component>.json.

    Keys starting with "_" are notes for the reader. Relative paths in *_FILE and
    *_DIR settings are resolved from the repository root.
    """
    path = os.path.join(CONFIG_DIR, f"{component}.json")
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    runs = {}
    for name, run in raw.items():
        if name.startswith("_"):
            continue
        if not run.get("about"):
            raise ValueError(f"Run '{name}' in {path} needs an \"about\" line")
        runs[name] = {k: (os.path.join(REPO_ROOT, v)
                          if isinstance(v, str) and k.endswith(("_FILE", "_DIR")) and not os.path.isabs(v) else v)
                      for k, v in run.items()}
    return runs


def run_names(runs, requested):
    """Expands ["all"] to every run name; keeps the given order otherwise."""
    return list(runs) if requested == ["all"] else requested


def list_runs(runs):
    width = max(len(name) for name in runs)
    for name, run in runs.items():
        print(f"  {name:<{width}}  {run['about']}")


def missing_file_error(path) -> FileNotFoundError:
    """FileNotFoundError; for the Azure user file, says how to request it."""
    if is_private_users_file(path):
        return FileNotFoundError(f"{path} is not in the public repository (available on request); "
                                 f"see {AZURE_USERS_README}")
    return FileNotFoundError(path)


def is_private_users_file(path) -> bool:
    return path is not None and os.path.basename(str(path)) == os.path.basename(AZURE_USERS_FILE)


def require_file(path):
    if path is not None and not os.path.exists(path):
        raise missing_file_error(path)


def check_files_exist(*paths):
    """Checks the input files of a config. A missing Azure user file (not public) is reported only
    when it is loaded, so the settings can still be read and checked without it."""
    for path in paths:
        if path is not None and not os.path.exists(path) and not is_private_users_file(path):
            raise missing_file_error(path)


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
    if is_private_users_file(users_file) and not os.path.exists(users_file):
        print(f"Note: {missing_file_error(users_file)}. Holder counts are left out.")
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
