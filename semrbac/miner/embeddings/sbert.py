"""
Sentence-BERT embedding, as in
legacy/Semantic_RBAC_Project/notebooks/ModifiedMetrics/MM_sbert.ipynb (same
in UM_sbert, MM_sbert_experiments and MM_sbert_hierarchy).
"""

# --- imports ---
from typing import Dict

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer


def generate_permission_vectors(permission_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Generates semantic vectors for permissions using SBERT."""
    print("[Phase 1] Generating semantic vectors for permissions...")
    model = SentenceTransformer('all-MiniLM-L6-v2')

    # Ensure we align permissions and descriptions correctly
    perms = permission_df['Permission'].tolist()
    descs = permission_df['description'].tolist()

    embeddings = model.encode(descs)
    return {perm: vec for perm, vec in zip(perms, embeddings)}
