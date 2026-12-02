> **Note:** This is the original README of the `Semantic_RBAC_Project` repository, kept for reference. In this merged repository the notebooks are in `legacy/miner_notebooks/` and read data from `data/azure/`. The maintained version is the `semrbac.miner` package; see [docs/miner.md](../../docs/miner.md).

# Semantic RBAC Project

Role mining from Azure RBAC data using semantic clustering of permission descriptions, comparing multiple embedding models.

## What it does

1. Builds a User-Permission Assignment (UPA) matrix from the two Azure CSVs (671 users, 528 permissions, 35,505 assignments).
2. Clusters permissions into 5 semantic groups based on embeddings of their descriptions.
3. Mines roles within those clusters using FastMiner + Delta-Approx-RMP, in two modes:
   - **Standard miner** — run separately inside each cluster.
   - **Global miner** — candidates pooled across all clusters, one coverage pass over the whole set.
4. Evaluates mined roles against the real Azure roles using Jaccard similarity and semantic cohesion.

## Embeddings compared

- SBERT
- GloVe (100d and 300d)
- FastText
- Word2Vec

## Repo structure

```
data/         Source CSVs (Azure_Permission_Assignment.csv, Azure_User_Assignment.csv)
notebooks/    One notebook per embedding model
```

## Running a notebook

Each notebook reads the CSVs from `data/` and runs the full pipeline top to bottom for its embedding model.

Dependencies:

```
pip install pandas numpy scikit-learn sentence-transformers gensim matplotlib
```

## Contributing

Notebooks use `nbstripout` to keep cell outputs out of git history. After cloning, run:

```
pip install nbstripout
nbstripout --install
```
