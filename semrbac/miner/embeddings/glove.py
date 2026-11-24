"""
GloVe embedding, as in
legacy/Semantic_RBAC_Project/notebooks/ModifiedMetrics/MM_glove.ipynb (same in
UM_glove). As in the notebook, the model is loaded when this file is imported
(first run downloads it).
"""

# --- imports ---
from typing import Dict

import numpy as np
import pandas as pd

import re
import gensim.downloader as api

# ==============================================================================
# EMBEDDING: GloVe  (glove-wiki-gigaword-100, 100-dimensional)
# ==============================================================================
# GloVe (Global Vectors for Word Representation) is a COUNT-BASED model.
# It creates word vectors by factorizing the word co-occurrence matrix across a corpus.
# Here we use the Wikipedia + Gigaword pre-trained variant (100d).
# Sentence embedding = MEAN of all known token vectors in the description.

print("Loading GloVe model (glove-wiki-gigaword-100)... this may take a minute on first run.")
_glove_model = api.load("glove-wiki-gigaword-100")
print(f"GloVe model loaded. Vocabulary size: {len(_glove_model)}")

def _text_to_glove_vector(text: str, model) -> np.ndarray:
    """Tokenizes text and averages GloVe vectors of known words."""
    tokens = re.sub(r"[^a-z0-9\s]", "", text.lower()).split()
    vecs = [model[t] for t in tokens if t in model]
    if vecs:
        return np.mean(vecs, axis=0)
    # Fallback: zero vector if no token found in vocabulary
    return np.zeros(model.vector_size)

def generate_permission_vectors(permission_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Generates semantic vectors for permissions using GloVe embeddings."""
    print("[Phase 1] Generating semantic vectors for permissions using GloVe...")
    perms = permission_df['Permission'].tolist()
    descs = permission_df['description'].tolist()
    embeddings = [_text_to_glove_vector(d, _glove_model) for d in descs]
    return {perm: vec for perm, vec in zip(perms, embeddings)}
