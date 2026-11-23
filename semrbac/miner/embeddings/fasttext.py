"""
FastText embedding, as in
legacy/Semantic_RBAC_Project/notebooks/ModifiedMetrics/MM_fasttext.ipynb (same in
UM_fasttext). As in the notebook, the model is loaded when this file is
imported (first run downloads it).
"""

# --- imports ---
from typing import Dict

import numpy as np
import pandas as pd

import re
import gensim.downloader as api

# ==============================================================================
# EMBEDDING: FastText  (fasttext-wiki-news-subwords-300, 300-dimensional)
# ==============================================================================
# FastText extends Word2Vec by representing each word as a BAG OF CHARACTER N-GRAMS.
# This makes it robust to out-of-vocabulary words and morphological variations.
# We use the Wikipedia News pre-trained variant (300d).
# Sentence embedding = MEAN of all token vectors (FastText handles OOV via subwords).

print("Loading FastText model (fasttext-wiki-news-subwords-300)... this may take a minute on first run.")
_ft_model = api.load("fasttext-wiki-news-subwords-300")
print(f"FastText model loaded. Vocabulary size: {len(_ft_model)}")

def _text_to_fasttext_vector(text: str, model) -> np.ndarray:
    """Tokenizes text and averages FastText vectors.
    FastText can handle OOV words via subword character n-grams,
    but gensim's KeyedVectors interface falls back to zero for truly unknown tokens.
    We use .get_vector() which leverages subwords when available.
    """
    tokens = re.sub(r"[^a-z0-9\s]", "", text.lower()).split()
    if not tokens:
        return np.zeros(model.vector_size)
    vecs = []
    for t in tokens:
        try:
            vecs.append(model.get_vector(t, norm=False))
        except KeyError:
            pass  # token not in vocab even via subwords
    if vecs:
        return np.mean(vecs, axis=0)
    return np.zeros(model.vector_size)

def generate_permission_vectors(permission_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Generates semantic vectors for permissions using FastText embeddings."""
    print("[Phase 1] Generating semantic vectors for permissions using FastText...")
    perms = permission_df['Permission'].tolist()
    descs = permission_df['description'].tolist()
    embeddings = [_text_to_fasttext_vector(d, _ft_model) for d in descs]
    return {perm: vec for perm, vec in zip(perms, embeddings)}
