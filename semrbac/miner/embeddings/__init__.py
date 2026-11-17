"""
================================================================================
semrbac.miner.embeddings

Each notebook defines its own generate_permission_vectors(); the only real
difference between MM_sbert, MM_glove, MM_fasttext and MM_word2vec (and the UM_
twins) is that function. Each one is kept in its own file:

  sbert.py     from MM_sbert.ipynb     SBERT all-MiniLM-L6-v2
  glove.py     from MM_glove.ipynb     GloVe glove-wiki-gigaword-100
  fasttext.py  from MM_fasttext.ipynb  FastText fasttext-wiki-news-subwords-300
  word2vec.py  from MM_word2vec.ipynb  Word2Vec word2vec-google-news-300
  tfidf.py     TF-IDF, no download, for install checks and the tests.
               Not used for any reported number.

The miner functions call a global generate_permission_vectors(). This file
provides that name and forwards the call to the embedding chosen with use(). A
file is imported only when chosen,
so e.g. the Word2Vec model (1.6 GB) is downloaded only when you ask for it.

    from semrbac.miner import embeddings
    embeddings.use("glove")
================================================================================
"""

import importlib

EMBEDDINGS = ("sbert", "glove", "fasttext", "word2vec", "tfidf")

_selected = {"name": "sbert", "module": None}


def use(name: str):
    """Chooses the embedding every miner function will use from now on."""
    if name not in EMBEDDINGS:
        raise ValueError(f"Unknown embedding '{name}'; choose from {EMBEDDINGS}")
    _selected["module"] = importlib.import_module(f"semrbac.miner.embeddings.{name}")
    _selected["name"] = name


def current() -> str:
    """Name of the embedding in use."""
    return _selected["name"]


def generate_permission_vectors(permission_df):
    """{permission: vector} for a (Permission, description) table, with the chosen embedding."""
    if _selected["module"] is None:
        use(_selected["name"])
    return _selected["module"].generate_permission_vectors(permission_df)
