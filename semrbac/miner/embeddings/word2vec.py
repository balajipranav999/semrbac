"""
Word2Vec embedding, as in
legacy/Semantic_RBAC_Project/notebooks/ModifiedMetrics/MM_word2vec.ipynb (same in
UM_word2vec). As in the notebook, the model is loaded when this file is
imported (first run downloads about 1.6 GB).
"""

# --- imports ---
from typing import Dict

import numpy as np
import pandas as pd

import re
import gensim.downloader as api

# ==============================================================================
# EMBEDDING: Word2Vec  (word2vec-google-news-300, 300-dimensional)
# ==============================================================================
# Word2Vec is a PREDICTION-BASED model trained with either Skip-Gram or CBOW.
# It learns vectors by predicting surrounding words (or vice versa).
# Here we use Google's pre-trained model on ~100B words of Google News (300d).
# Sentence embedding = MEAN of all known token vectors in the description.
# NOTE: The Google News model is ~1.6 GB — Colab will take ~1-2 min to download.

print("Loading Word2Vec model (word2vec-google-news-300)... this may take 1-2 min on first run.")
_w2v_model = api.load("word2vec-google-news-300")
print(f"Word2Vec model loaded. Vocabulary size: {len(_w2v_model)}")

def _text_to_w2v_vector(text: str, model) -> np.ndarray:
    """Tokenizes text and averages Word2Vec vectors of known words."""
    tokens = re.sub(r"[^a-z0-9\s]", "", text.lower()).split()
    vecs = [model[t] for t in tokens if t in model]
    if vecs:
        return np.mean(vecs, axis=0)
    return np.zeros(model.vector_size)

def generate_permission_vectors(permission_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Generates semantic vectors for permissions using Word2Vec embeddings."""
    print("[Phase 1] Generating semantic vectors for permissions using Word2Vec...")
    perms = permission_df['Permission'].tolist()
    descs = permission_df['description'].tolist()
    embeddings = [_text_to_w2v_vector(d, _w2v_model) for d in descs]
    return {perm: vec for perm, vec in zip(perms, embeddings)}
