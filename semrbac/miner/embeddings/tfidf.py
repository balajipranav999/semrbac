"""
TF-IDF "embedding" of the permission descriptions. It needs no download, so it
is used for install checks, the demo and the tests. No reported number uses it.
Same input and output as generate_permission_vectors() in the other files.
"""

from typing import Dict

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


def generate_permission_vectors(permission_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Generates TF-IDF vectors for permissions (no model download)."""
    print("[Phase 1] Generating TF-IDF vectors for permissions...")
    perms = permission_df['Permission'].tolist()
    descs = permission_df['description'].astype(str).tolist()
    embeddings = TfidfVectorizer().fit_transform(descs).toarray()
    return {perm: vec for perm, vec in zip(perms, embeddings)}
