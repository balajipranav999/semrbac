# Start here

This page explains SemRBAC in plain words: what it does, the terms it uses, and which page to read next.

## The problem in one paragraph

Companies control who can do what with **roles**. A role (for example "Billing Administrator") is a named bundle of **permissions** (for example "read invoices", "update payment methods"), and each user gets one or more roles. **Role mining** tries to find a good set of roles automatically from who currently has which permission. Classic role mining only looks at *who has what*: permissions are anonymous columns, so a mined role can mix unrelated areas of access. SemRBAC uses natural language processing to also read *what each permission means* (its text description). It uses that meaning to **generate and validate role data** with a language model and retrieval (RAG), and to **mine roles** whose permissions belong together.

## What is in this repository

| Part | Question it answers | Command | Page |
|---|---|---|---|
| **generator** | Can a language model write the permissions of every role, and how close are they to the real ones? | `python semrbac/generator/main.py` | [generator.md](generator.md) |
| **miner** | What roles do we get if meaning decides which permissions may go together and user data decides which roles exist? | `python -m semrbac.miner` | [miner.md](miner.md) |
| **baselines** | What do other methods (mining without meaning, Boolean factorisation, an LLM) find? | `python -m semrbac.baselines` | [baselines.md](baselines.md) |
| **evaluate** | How good is a set of roles? Same scores for every method. | `python -m semrbac.evaluate` | [evaluate.md](evaluate.md) |
| **annotate** | How good are the roles I already have? Measures cohesion and purpose alignment of every role and flags the ones to review (too broad, off-purpose, single-permission, no description, unused). | `python -m semrbac.annotate` | [annotate.md](annotate.md) |

The annotator, miner, baselines and evaluate commands take `--config <file>`: a small JSON file that holds all the settings for one experiment. They are all in [configs/](../configs/), explained in [configs/README.md](../configs/README.md). The generator has its own settings file, `semrbac/generator/config.py`.

The miner functions are shared with the `MM_*` / `UM_*` notebooks, so the command line and the notebooks give the same roles.

## Words used everywhere

| Term | Meaning |
|---|---|
| **UA, PA** | User-role assignment (which roles each user has) and role-permission assignment (which permissions each role grants). |
| **UPA** (user-permission assignment) | UA x PA: a table with one row per user and one column per permission, saying who has what. A user holds a permission if at least one of their roles grants it. |
| **Sub-UPA** | The UPA cut down to the permissions of one cluster. Users with none of those permissions are left out. Every tick of the UPA lands in exactly one sub-UPA. |
| **Candidate role** | A possible role: a set of permissions that some users share. FastMiner produces them: every user's permission set plus the overlap of every two sets. |
| **δ-Approx** | Picks candidate roles one by one until (1 - δ) of the ticks are explained. The picked candidates are the **mined roles**. |
| **Coverage** | Share of the ticks in the UPA that the mined roles give back, if every user gets each role whose permissions they all hold. 100% = every user's access is fully explained by roles. |
| **False positive** | A permission a method gives a user who did not have it. The miner never does this; the Boolean baseline can. |
| **Cohesion** | How similar in meaning the permissions inside one role are, from 0 to 1. Each description is turned into a vector of numbers (an **embedding**), and cohesion is the average similarity between every pair. |
| **Embedding** | A list of numbers that stands for the meaning of a text; similar meanings give similar numbers, compared by **cosine similarity** (near 1 = similar, near 0 = unrelated). SemRBAC uses **Sentence-BERT** (`all-MiniLM-L6-v2`, 384 numbers), which reads the whole description; Word2Vec, GloVe and FastText average single words and are kept for comparison. (`tfidf` is a download-free stand-in for install checks only.) |
| **K-Means** | Groups the permission embeddings into K clusters: each permission joins the nearest centre, each centre moves to the mean of its members, until nothing changes. |
| **Jaccard (alignment)** | How close a mined role is to the closest real role, based on the permissions they share. |
| **K** | How many groups (clusters) the permissions are split into by meaning before mining. |
| **DELTA** | When to stop adding roles: the share of the UPA that may stay unexplained. |
| **Unmodified metric** | The coverage-only way to pick the next role: the one that covers the most uncovered ticks. The `UM_*` notebooks and `unmodified_*` configs. |
| **Modified metric** | The SemRBAC way: considers both coverage gain and cohesion. Prefers roles that are both useful and meaningful. The `MM_*` notebooks and `modified_*` configs. |
| **Standard / global strategy** | Standard mines inside each cluster separately; global pools candidates from all clusters and picks once. |
| **RAG, knowledge base** | Retrieval-augmented generation: the generator embeds chunks of the Microsoft Graph API documentation once (the knowledge base) and puts the chunks closest to a role's description into the prompt. |
| **Few-shot, retrieval, hybrid** | The generator's prompting strategies: example roles only (`few-shot`), documentation chunks only (`rag`), or both (`rag-few-shot`, the default). |
| **Namespace** | The generator's shared permission vocabulary: drafts of all roles grouped by meaning, one wording kept per group. Every draft is then replaced by its nearest namespace entry. |
| **Alignment score** | The generator's main score: generated and real permissions of a role are paired one-to-one by the Hungarian method (highest total similarity), and the similarities of the pairs are averaged. |
| **Baseline** | A method we compare against. See [baselines.md](baselines.md). |
| **Checksum** | A fingerprint of a file, used to prove you have the exact released data. See [data/README.md](../data/README.md#checksums-in-plain-words). |

## Where to go next

- **Just want to see it work:** [notebooks/quickstart.ipynb](../notebooks/quickstart.ipynb) (Colab, a few minutes) or the hosted demos listed in the main [README](../README.md#live-demos).
- **Want the modified vs unmodified results:** the notebooks in [notebooks/ModifiedMetrics/](../notebooks/ModifiedMetrics/) and [notebooks/UnmodifiedMetrics/](../notebooks/UnmodifiedMetrics/), or their configs (`configs/miner/modified_*.json`, `unmodified_*.json`); see [notebooks/README.md](../notebooks/README.md).
- **Want every number in the paper:** `bash scripts/reproduce_paper.sh`, see [scripts/README.md](../scripts/README.md).
- **Want to know what each file in the data is:** [data/README.md](../data/README.md).

## Other pages in this folder

| Page | Content |
|---|---|
| [annotate.md](annotate.md) | Role annotator: cohesion, purpose alignment, tiers and review flags |
| [miner.md](miner.md) | Miner steps, every setting, outputs |
| [baselines.md](baselines.md) | The four baselines and their settings |
| [evaluate.md](evaluate.md) | Every score and its exact definition |
| [generator.md](generator.md) | The LLM role generator: six stages, setup, usage |
| [reports/](reports/) | Earlier analysis write-ups (cohesion analysis, single-permission roles, unmodified metric report) |
