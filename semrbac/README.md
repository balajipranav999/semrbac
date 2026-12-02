# semrbac: the Python package

This folder holds all SemRBAC code. Each component is a folder with its own guide next to its code. Folder names show the part of the work they belong to: `miner*` for role mining, `generator` for role generation.

| Part | Component | Purpose | Command | Guide |
|---|---|---|---|---|
| Role generation | **RBAC generator: PA generator and UA generator** | PA generator: a language model writes the permissions of every role; PA validation measures their closeness to the real ones. UA generator: synthetic users are given the roles (UA, UPA), compared with the Azure user-role assignment data. | `python semrbac/generator/main.py` | [generator/README.md](generator/README.md) |
| Role mining | **Semantic role miner** | Mines roles in which meaning decides the permissions that may go together and user data decides the roles that exist. Three metrics (modified, modified without coverage target, unmodified baseline), four embeddings. | `python -m semrbac.miner --run ...` | [miner/README.md](miner/README.md) |
| Baselines | **Baselines** | LLM and LLM-with-UPA role design, scored like every other method. | `python -m semrbac.baselines --run ...` | [baselines/README.md](baselines/README.md) |
| Role mining | **Evaluation** | Scores a set of roles. One set of metrics for the miner, its baselines and any other role set. | `python -m semrbac.evaluate --roles ...` | [evaluate/README.md](evaluate/README.md) |
| Existing catalogues | **Role annotator** | Reviews the roles of an existing catalogue: cohesion, purpose alignment, tiers and review flags. | `python -m semrbac.annotate --run ...` | [annotate/README.md](annotate/README.md) |

`shared.py` is shared by the miner, the baselines, the evaluation and the annotator: it reads the CSVs, turns descriptions into embeddings for the annotator and holds `Settings`, the base class of every `Config`. The generator does not use it; it has its own `generator/utils_data.py`.

In the miner, the baselines and the annotator, `__main__.py` is the command line and `config.py` holds every setting with its default (`Config`). The named runs of the paper are in one JSON file per component in [configs/](../configs/README.md). A run is a name, a one-line `about` and the settings that differ from the defaults; `--run <name>` runs it and `--list` lists them. The generator has its own settings file, `generator/config.py`.

The miner, the baselines and `python -m semrbac.evaluate` score roles with the same function (`evaluate/report.py: evaluate_roles`), so their numbers can be compared directly.

## Terms

| Term | Meaning |
|---|---|
| **UA, PA** | User-role assignment (which roles each user has) and role-permission assignment (which permissions each role grants). |
| **UPA** (user-permission assignment) | UA x PA: a table with one row per user and one column per permission. A user holds a permission if at least one of their roles grants it. |
| **Sub-UPA** | The UPA restricted to the permissions of one cluster. Users with none of those permissions are left out. Every user-permission pair of the UPA lands in exactly one sub-UPA. |
| **Candidate role** | A set of permissions that some users share. FastMiner produces them: every user's permission set plus the overlap of every two sets. |
| **δ-Approx** | Picks candidate roles one by one until the required share of the user-permission pairs is explained. The picked candidates are the **mined roles**. |
| **Coverage** | Share of the user-permission pairs that the mined roles give back, if every user gets each role whose permissions they all hold. 100% means every user's access is fully explained by roles. |
| **Ground truth** | Azure's own 115 built-in roles (the `Role` column of `data/azure/Azure_Permission_Assignment.csv`). Every mined, generated and baseline role set is compared with it; scored against itself it has 100% coverage and Jaccard 1.0. |
| **Embedding** | A vector that represents the meaning of a text; similar meanings give similar vectors, compared by **cosine similarity**. SemRBAC uses **Sentence-BERT** (`all-MiniLM-L6-v2`), which reads the whole description; Word2Vec, GloVe and FastText average single words and are kept for comparison. |
| **Cohesion** | Similarity in meaning of the permissions inside one role: the average cosine similarity between every pair of their embeddings. |
| **K-Means, K** | Groups the permission embeddings into K clusters by meaning before mining. |
| **DELTA** | Stopping point for adding roles: the share of the UPA that may stay unexplained. |
| **Unmodified metric** | The baseline selection rule of the miner (`miner/unmodified.py`, runs `unmodified_*`): picks the next role by coverage only, the candidate that covers the most uncovered pairs. |
| **Modified metric** | The SemRBAC metric (`miner/modified.py`): considers both coverage gain and cohesion, so it prefers roles that are both useful and meaningful. `miner/modified_no_delta.py` is the same metric without a coverage target. |
| **Standard / global strategy** | Standard mines inside each cluster separately; global pools the candidates of all clusters and selects once. |
| **Jaccard (alignment)** | Closeness of a mined role to the nearest ground-truth role, based on the permissions they share. |
| **RAG, knowledge base** | Retrieval-augmented generation (optional): the knowledge base is a list of permission entries (name and description) from a catalogue or documentation; for Azure, the catalogue of all Microsoft Entra actions, which says nothing about which role holds which action. The descriptions of the entries closest to a role's description are put into the prompt. |
| **Prompting strategies** | `zero-shot` (role name and description only), `few-shot` (+ example roles), `rag` (+ knowledge-base entries), `rag-few-shot` (+ both, the default). |
| **Namespace** | The generator's shared permission vocabulary: drafts of all roles grouped by meaning, one wording kept per group. Every draft is then replaced by its nearest namespace entry. |
| **Alignment score** | The generator's main score: generated and real permissions of a role are paired one-to-one by the Hungarian method, and the similarities of the pairs are averaged. |
| **Cohesion / purpose alignment (annotator)** | The annotator's two scores for an existing role: relatedness of its permissions, and their match with the role description. See [annotate/README.md](annotate/README.md). |
