# Results

All numbers come from the code in this repository, run on the Azure data (and, for the generator, the AWS data) on one CPU-only machine with `llama3.1:8b` (Ollama, seed 42). The generated files are in [data/synthetic/](../data/synthetic/DATASHEET.md), so every number can be checked without running a model.

## RBAC Role Permission Generator

Synthetic RBAC data from role descriptions:

- the **RBAC Role Permission Generator** (role-permission assignment): a language model writes the permissions of each role from its description;
- optional add-on, the **UA generator** (user-role assignment): synthetic users are given the roles, and their permissions follow (UPA = UA x PA).

### RBAC Role Permission Generator (role-permission): every scenario on all 115 roles

A PA scenario is one prompting strategy x one count rule: 20 scenarios, each run on all 115 Azure roles and compared with their real permissions. Files: [data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b/](../data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b/README.md).

- **Strategies.** `zero-shot`: the role name and description only. `few-shot`: plus two example roles with a few of their permissions (never the role being generated). `rag`: plus the closest entries of a knowledge base of Microsoft Entra action descriptions (no role data). `rag-few-shot`: both. The example roles are drawn at random by default; `-similar`: the roles whose descriptions are closest in meaning; `-noseed`: drawn at random without a fixed seed, as in the original study.
- **Count rules.** `fixed`: 10 permissions per role. `range`: 5 to 20. `per-role-gt`: the real number of permissions of each role. Only `per-role-gt` reads the ground truth, so it is a reference setting, not a fair generation setting.

| Count rule | Strategy | Precision (= alignment) | Recall | F1 |
|---|---|---|---|---|
| per-role-gt (reads the ground truth) | zero-shot | 0.4665 | 0.3604 | 0.4066 |
|  | few-shot | 0.4961 | 0.3847 | 0.4334 |
|  | few-shot-noseed | 0.4998 | 0.3739 | 0.4278 |
|  | few-shot-similar | 0.5196 | 0.3940 | 0.4481 |
|  | rag | 0.5577 | 0.4842 | 0.5183 |
|  | rag-few-shot | 0.5811 | 0.4934 | 0.5337 |
|  | rag-few-shot-noseed | 0.5814 | 0.4924 | 0.5332 |
|  | rag-few-shot-similar | **0.6027** | **0.5152** | **0.5555** |
| range (5-20) | zero-shot | 0.4747 | 0.3993 | 0.4337 |
|  | few-shot | 0.5056 | 0.4174 | 0.4573 |
|  | few-shot-similar | 0.5591 | 0.4635 | 0.5068 |
|  | rag | 0.6260 | 0.5266 | 0.5720 |
|  | rag-few-shot | 0.6439 | 0.5413 | 0.5882 |
|  | rag-few-shot-similar | **0.6659** | **0.5452** | **0.5996** |
| fixed (10) | zero-shot | 0.4722 | 0.3596 | 0.4083 |
|  | few-shot | 0.5121 | 0.4028 | 0.4509 |
|  | few-shot-similar | 0.5442 | 0.4251 | 0.4773 |
|  | rag | 0.6254 | 0.5072 | 0.5601 |
|  | rag-few-shot | 0.6547 | 0.5390 | 0.5913 |
|  | rag-few-shot-similar | **0.6619** | **0.5406** | **0.5951** |

Real roles: 13.9 permissions on average (up to 213).

- **Measures.** Each generated permission is paired one-to-one with a real one so that the total Sentence-BERT similarity $S$ of the $m = \min(n_G, n_R)$ pairs is as large as possible ($n_G$ generated, $n_R$ real). Precision (= alignment) $= S / m$, the mean similarity of the matched pairs; recall $= S / n_R$, so a real permission with no partner counts 0. Precision and recall are averaged over the 115 roles, and F1 $= 2PR / (P + R)$ is computed from the two averages ([formulas](../semrbac/generator/README.md#pa-validation-reads-the-ground-truth)).
- **The knowledge base matters most.** Under every count rule: rag-few-shot > rag > few-shot > zero-shot. Each RAG prompt gets the 25 closest entries of the knowledge base. RAG raises precision by 0.08-0.15 and F1 by 0.11-0.15. The knowledge base shares wording with the real catalogue (563 of 571 real descriptions appear in it) but says nothing about which action belongs to which role.
- **Similar examples beat random ones in every setting**: +0.007 to +0.054 precision and +0.004 to +0.050 F1 (rag-few-shot: 0.581 to 0.603, 0.644 to 0.666, 0.655 to 0.662). `rag-few-shot-similar` is the best setting under every count rule.
- **The seed of the example draw does not matter.** Drawn without a seed, few-shot gives 0.500 against 0.496 and rag-few-shot 0.581 against 0.581 (F1 within 0.006), so the results do not depend on which random example roles are shown.
- **Count rules.** `range` and `fixed` agree within 0.011 precision for the RAG strategies. `per-role-gt` scores lower (precision 0.60 against 0.66-0.67, F1 0.56 against 0.60 for the best setting), because told the real count the model writes short lists for small roles.
- **Small roles.** 48 of the 115 roles have fewer than 5 real permissions but get at least 5 in `range`; their precision and recall are 0.73. On the 67 roles with 5 or more real permissions, precision is 0.62 and recall 0.41 (rag-few-shot-similar).
- **The hardest roles.** With the best setting (rag-few-shot-similar + range), 27 of the 115 roles have precision below 0.5; the weakest are small or support roles (e.g. B2C IEF Policy Administrator, Directory Synchronization Accounts, SharePoint Administrator). Many real roles also hold generic permissions that their description does not suggest (read the Microsoft 365 admin center, manage service requests, read and configure service health).

### AWS: 20 roles

The same generator on the 20 AWS roles of [data/aws/](../data/aws/DATASHEET.md), with the same model, prompt, seed and scoring; all six strategies, each under the three count rules. A real AWS role holds 188.5 permissions on average (6 to 1,145), so the counts are larger: `fixed` 50, `range` 40-60, `per-role-gt` the real count, at most 60. Files: [data/synthetic/aws_generator-20-roles-scenarios_llama3.1-8b/](../data/synthetic/aws_generator-20-roles-scenarios_llama3.1-8b/README.md).

| Count rule | Strategy | Precision (= alignment) | Recall | F1 |
|---|---|---|---|---|
| range (40-60) | zero-shot | 0.5315 | 0.1612 | 0.2473 |
|  | few-shot | 0.7355 | 0.1723 | 0.2792 |
|  | few-shot-similar | 0.7354 | 0.2006 | 0.3152 |
|  | rag | 0.5919 | 0.2480 | 0.3496 |
|  | rag-few-shot | 0.7445 | 0.2619 | 0.3875 |
|  | rag-few-shot-similar | **0.7497** | **0.2833** | **0.4112** |
| fixed (50) | zero-shot | 0.5388 | 0.1821 | 0.2722 |
|  | few-shot | 0.7311 | 0.1654 | 0.2698 |
|  | few-shot-similar | **0.7543** | 0.1979 | 0.3135 |
|  | rag | 0.5975 | 0.2421 | 0.3445 |
|  | rag-few-shot | 0.7485 | **0.2733** | **0.4004** |
|  | rag-few-shot-similar | 0.7358 | 0.2711 | 0.3963 |
| per-role-gt (real count, at most 60) | zero-shot | 0.5091 | 0.1792 | 0.2651 |
|  | few-shot | 0.7208 | 0.1624 | 0.2650 |
|  | few-shot-similar | 0.7336 | 0.2050 | 0.3204 |
|  | rag | 0.5644 | 0.2495 | 0.3460 |
|  | rag-few-shot | 0.7346 | **0.2948** | **0.4208** |
|  | rag-few-shot-similar | **0.7416** | 0.2674 | 0.3931 |

- **Measures.** As above, averaged over the 20 roles.
- **The knowledge base matters most.** The knowledge base is every action of the AWS Service Authorization Reference (23,884 actions of 476 services); each RAG prompt gets the 60 closest entries, searched with the role name and description. 2,501 of the 2,506 real actions appear in it, but it says nothing about which action belongs to which role. Retrieval raises recall from 0.16-0.21 to 0.24-0.29; rag-few-shot-similar raises precision by 0.20-0.23 and F1 by 0.12-0.16 over zero-shot.
- **Examples raise precision.** Without retrieval, examples raise precision from 0.51-0.54 to 0.72-0.75; with retrieval, from 0.56-0.60 to 0.73-0.75.
- **Similar examples.** For 18 of the 20 roles the most similar example is the other role of the same service (`AmazonS3ReadOnlyAccess` for `AmazonS3FullAccess`), whose actions overlap, so the similar rows are an upper bound. They give the best F1 only under `range`; under `fixed` and `per-role-gt`, rag-few-shot with random examples is ahead by 0.004 and 0.028.
- **Count rules.** The best F1 per rule is 0.411 (`range`), 0.400 (`fixed`) and 0.421 (`per-role-gt`). Smaller counts (`fixed` 25, `range` 10-50) gave recall 0.21-0.25.
- **Larger count (60-80).** rag-few-shot-similar with `range` 60-80 (`--platform aws-large`, 80 RAG entries) reaches precision 0.7212, recall 0.3143 and F1 0.4378, against 0.7497, 0.2833 and 0.4112 with 40-60. Asked for 60-80, the model writes 48 permissions per role on average (44 after de-duplication; 38 with 40-60), so a larger count raises recall only a little. Files: [data/synthetic/aws_generator-20-roles-60-80_llama3.1-8b/](../data/synthetic/aws_generator-20-roles-60-80_llama3.1-8b/README.md).
- **The hardest roles.** With the best setting (rag-few-shot-similar + range), 8 of the 20 roles have precision below 0.7; the weakest are AmazonSNSReadOnlyAccess (0.48), AmazonSNSFullAccess (0.50), AmazonRDSReadOnlyAccess and IAMReadOnlyAccess (0.59). Read-only roles score lower than full-access roles (0.70 against 0.80 on average).

### Optional UA generator (user-role): scenarios

A UA scenario is one role map x one UA method. [run_ua_scenarios.py](../semrbac/generator/run_ua_scenarios.py) runs them on any PA run folder (see Reproducing).

- **Role maps.** Any PA scenario above, or `ground-truth` (the real permissions of the 115 roles).
- **Users.** 671, as many as the Azure users who hold a role, with 1 to 3 roles each.
- **UA methods.** `random`: roles drawn uniformly (baseline). `cluster-spread` / `cluster-cohesive`: the roles are grouped by meaning, and a user's roles come from different groups / from one group. `llm`: a language model assigns the roles from their permissions.
- **Measures.** The synthetic user-role assignment is compared with the Azure user-role assignment data by distributions, since synthetic and real users are not paired (roles per user, users per role, co-assigned role pairs), and the semantic role miner is run on the synthetic UPA (coverage, Jaccard to the planted roles, cohesion).

## Role miner and baselines

All 671 Azure users with roles and the 528 permissions they hold (35,505 user-permission pairs). The **ground truth** is Azure's own 115 built-in roles, the `Role` column of `Azure_Permission_Assignment.csv`. Every method is scored against it with the same code ([semrbac/evaluate/](../semrbac/evaluate/README.md)), and the ground truth is scored the same way as a reference row.

- **Coverage** is the share of the 35,505 real user-permission pairs that the roles rebuild. A user gets a role only if they hold all of its permissions, and the rebuilt pairs are the permissions of the roles each user gets; no permission is ever given to a user who did not hold it.
- **Jaccard** is the similarity of each role $P$ to its closest ground-truth role $A$, $\max_A \lvert P \cap A \rvert / \lvert P \cup A \rvert$, averaged over the roles. 1.0 = the role is exactly an Azure role.
- **Cohesion** is the closeness in meaning of the permissions within a role: the mean cosine similarity of the Sentence-BERT embeddings of their descriptions over all pairs. Single-permission roles get a cohesion of 1.0, so the column *Cohesion, 2+ permissions* leaves them out.

### Role selection with the modified metric

1. **Embed**: each permission description becomes a vector (Sentence-BERT unless stated).
2. **Cluster**: K-Means splits the 528 permissions into K = 5 groups of similar meaning.
3. **Candidates**: FastMiner proposes candidate roles from the users' permission sets (each user's set, and the overlap of every two users' sets), inside each cluster.
4. **Select**: candidates are picked one at a time, each time the one with the highest score, until the chosen roles rebuild 90% of the pairs (coverage target, $\delta = 0.1$).

The **modified metric** is the score in step 4:

$$\text{score}(r) = 0.5 \times \frac{\text{new pairs } r \text{ covers}}{\text{pairs still uncovered}} + 0.5 \times \text{cohesion}(r)$$

The first part is coverage (how much new access the role explains), the second is cohesion (whether its permissions belong together).

### Results

| Method | Roles | Coverage | Jaccard | Cohesion | Cohesion, 2+ permissions | Single-permission roles |
|---|---|---|---|---|---|---|
| **Ground truth**: Azure's own roles (reference) | 115 | 100% | 1.0 | 0.4760 | 0.3913 | 16 |
| Semantic miner, modified metric, Standard | 47 | **92.57%** | 0.3600 | 0.7367 | 0.5580 | 19 |
| Semantic miner, modified metric, Global | 91 | 90.33% | 0.3433 | 0.6793 | 0.5831 | 21 |
| Baseline: unmodified (coverage-only) metric, Standard | 27 | 91.42% | **0.4065** | 0.4676 | 0.4676 | 0 |
| Baseline: unmodified (coverage-only) metric, Global | 23 | 90.33% | 0.3992 | 0.4510 | 0.4510 | 0 |
| Baseline: LLM (descriptions only) | 109 | 17.64% | 0.2578 | **0.7400** | **0.6502** | 28 |
| Baseline: LLM-with-UPA | 49 | 39.80% | 0.2831 | 0.5593 | 0.4733 | 8 |

- **Modified metric vs ground truth.** Even without single-permission roles (0.558-0.583), roles mined with the modified (semantic) metric are more cohesive than Azure's own roles (0.391), and they keep the same coverage as the coverage-only baseline (90-92.6%).
- **LLM baselines.** They make cohesive roles, but users seldom hold every permission of one, so coverage is low. 42 of the LLM's roles and 22 of the LLM-with-UPA roles are held completely by nobody. Listing the UPA (the users' permission sets) in the prompt more than doubles coverage.
- **Standard and Global.** Standard selects roles inside each of the 5 clusters, each to 90%; Global pools the candidates of all clusters and selects once.
- **Roles per user.** A mined role goes to every user who holds all of its permissions (`ua_<strategy>.json`). A user then gets 10.88 roles on average with Standard, 16.79 with Global and 6.89 without clustering, against 4.94 and 4.09 for the coverage-only baseline and 1.89 in the real Azure UA: semantic roles are smaller, so a user needs more of them.

## Role miner: embedding models and the coverage target

From the experiment notebooks (`MM_sbert`, `MM_sbert_experiments`, `MM_glove`, `MM_fasttext`, `MM_word2vec`): the same Azure data, modified metric, K = 5 permission clusters. The notebooks differ only in the embedding model and, for one, in the coverage target. The **No clustering** rows are added here: the same modified metric without step 2 (candidates and selection over all 528 permissions at once).

Cohesion is measured with the embedding of the same row, so compare it only with the ground-truth cohesion in that row, not across rows. This section uses **Cohesion** (all roles, a single-permission role counted as 1.0); the 2+ permissions value is in the [first table](#results).

| Embedding | Coverage target | Strategy | Roles | Coverage | Jaccard | Cohesion | Ground-truth cohesion (same embedding) |
|---|---|---|---|---|---|---|---|
| Sentence-BERT (`all-MiniLM-L6-v2`) | 90% (δ = 0.1) | Standard | 47 | 92.57% | 0.3600 | 0.7367 | 0.4760 |
| Sentence-BERT | 90% (δ = 0.1) | Global | 91 | 90.33% | 0.3433 | 0.6793 | 0.4760 |
| Sentence-BERT | 90% (δ = 0.1) | No clustering | 31 | 91.77% | 0.6841 | 0.5397 | 0.4760 |
| Sentence-BERT | none | Standard | 119 | 99.83% | 0.3871 | 0.5465 | 0.4760 |
| Sentence-BERT | none | Global | 77 | 86.25% | 0.3440 | 0.7157 | 0.4760 |
| GloVe (`glove-wiki-gigaword-100`) | 90% (δ = 0.1) | Standard | 35 | 91.50% | 0.2767 | 0.8831 | 0.8803 |
| GloVe | 90% (δ = 0.1) | Global | 72 | 90.28% | 0.2985 | 0.9418 | 0.8803 |
| GloVe | 90% (δ = 0.1) | No clustering | 9 | 90.44% | 0.8822 | 0.8498 | 0.8803 |
| FastText (`fasttext-wiki-news-subwords-300`) | 90% (δ = 0.1) | Standard | 36 | 91.35% | 0.2890 | 0.9011 | 0.8739 |
| FastText | 90% (δ = 0.1) | Global | 69 | 90.92% | 0.2512 | 0.9509 | 0.8739 |
| FastText | 90% (δ = 0.1) | No clustering | 9 | 91.55% | 0.9007 | 0.8353 | 0.8739 |
| Word2Vec (`word2vec-google-news-300`) | 90% (δ = 0.1) | Standard | 56 | 91.39% | 0.2855 | 0.8019 | 0.6515 |
| Word2Vec | 90% (δ = 0.1) | Global | 133 | 91.40% | 0.3458 | 0.7756 | 0.6515 |
| Word2Vec | 90% (δ = 0.1) | No clustering | 22 | 90.74% | 0.7814 | 0.7166 | 0.6515 |

- **Sentence-BERT separates the roles best.** With it, mined roles score 0.54-0.74 against 0.48 for Azure's own roles. GloVe and FastText average word vectors, so almost every pair of permission descriptions looks alike (ground truth 0.88 and 0.87), and they barely tell the mined roles from Azure's (Standard 0.883 vs 0.880, 0.901 vs 0.874). Word2Vec lies in between (0.72-0.80 vs 0.65).
- **The coverage target trades coverage for cohesion.** Without it, Standard keeps adding roles up to 99.83% coverage: 119 roles that match Azure's roles more closely (Jaccard 0.387), but with lower cohesion (0.547 against 0.737 with the target; Azure 0.476). Global without a target stops at 86.25%.
- **Without clustering, the roles get closer to Azure's.** K-Means splits 86 of the 100 Azure roles that users hold across two or more clusters, so a clustered miner can only find pieces of them. Without it, Sentence-BERT finds 31 roles, 10 identical to an Azure role, and Jaccard doubles (0.34-0.36 to 0.68); cohesion falls (0.540) but stays above Azure's (0.476).
- **Few roles without clustering.** Candidates can then be whole permission sets shared by many users (one set of 38 permissions is held by 214 users), and 90% is reached once over all pairs instead of in each of the 5 clusters, so a few large roles are enough. With GloVe and FastText the cohesion part barely differs between candidates (every pair looks alike), so selection follows coverage: 8 large roles (32-213 permissions) plus one single-permission role, below Azure's cohesion (0.850 vs 0.880, 0.835 vs 0.874).
- **Code.** Every row is produced by the code with `PYTHONHASHSEED=0`. The Sentence-BERT (90%), GloVe and Word2Vec Standard / Global rows equal the notebooks. `MM_fasttext` gives 36 and 69 roles (the 31 / 27 shown before were the `UM_fasttext` result). Without a target the notebook reported 117 and 124 roles at 99.98%; the current code gives 119 and 77.

### Cohesion check across embedding models

The table above scores cohesion with the same model that mined the roles. Here the roles of every row above are scored with all four embedding models, to check that the result does not depend on the scoring model agreeing with itself.

**Calculation.** Each permission description of a role is turned into a vector by the scoring model, and the cohesion of the role is the mean cosine similarity over all pairs of its permissions. A role with one permission counts as 1.0. Each cell is the mean over all roles of the row. The same roles get different values under each model, because each model gives other vectors: Word2Vec, GloVe and FastText build a description from its word vectors and find most descriptions alike, so their values are higher. Read each column on its own, against the ground-truth row of that column.

| Embedding (mining) | Coverage target | Strategy | Roles | Cohesion (Sentence-BERT) | Cohesion (Word2Vec) | Cohesion (GloVe) | Cohesion (FastText) |
|---|---|---|---|---|---|---|---|
| **Ground truth**: Azure's own roles | none (Azure's roles) | none (not mined) | 115 | 0.4760 | 0.6515 | 0.8803 | 0.8739 |
| Sentence-BERT (`all-MiniLM-L6-v2`) | 90% (δ = 0.1) | Standard | 47 | 0.7367 | 0.8108 | 0.9297 | 0.9253 |
| Sentence-BERT | 90% (δ = 0.1) | Global | 91 | 0.6793 | 0.7659 | 0.9169 | 0.9162 |
| Sentence-BERT | 90% (δ = 0.1) | No clustering | 31 | 0.5397 | 0.6711 | 0.8901 | 0.8783 |
| Sentence-BERT | none | Standard | 119 | 0.5465 | 0.6806 | 0.8825 | 0.8768 |
| Sentence-BERT | none | Global | 77 | 0.7157 | 0.7928 | 0.9271 | 0.9256 |
| GloVe (`glove-wiki-gigaword-100`) | 90% (δ = 0.1) | Standard | 35 | 0.5236 | 0.6784 | 0.8831 | 0.8765 |
| GloVe | 90% (δ = 0.1) | Global | 72 | 0.7053 | 0.8062 | 0.9418 | 0.9322 |
| GloVe | 90% (δ = 0.1) | No clustering | 9 | 0.3892 | 0.5654 | 0.8498 | 0.8399 |
| FastText (`fasttext-wiki-news-subwords-300`) | 90% (δ = 0.1) | Standard | 36 | 0.5489 | 0.6880 | 0.8893 | 0.9011 |
| FastText | 90% (δ = 0.1) | Global | 69 | 0.7311 | 0.8226 | 0.9432 | 0.9509 |
| FastText | 90% (δ = 0.1) | No clustering | 9 | 0.3659 | 0.5549 | 0.8372 | 0.8353 |
| Word2Vec (`word2vec-google-news-300`) | 90% (δ = 0.1) | Standard | 56 | 0.6804 | 0.8019 | 0.9229 | 0.9205 |
| Word2Vec | 90% (δ = 0.1) | Global | 133 | 0.5665 | 0.7756 | 0.9110 | 0.9111 |
| Word2Vec | 90% (δ = 0.1) | No clustering | 22 | 0.5453 | 0.7166 | 0.9045 | 0.8967 |

- The diagonal (mining model = scoring model) repeats the Cohesion column of the table above.

### Files

- The repository code is a copy of the notebook functions ([modified.py](../semrbac/miner/modified.py), [unmodified.py](../semrbac/miner/unmodified.py)); `tests/test_miner_notebook_sync.py` checks that they stay identical. The unmodified baseline rows equal `UnmodifiedMetrics/Report.md` exactly. No clustering is in [noclust.py](../semrbac/miner/noclust.py).
- Miner runs use `PYTHONHASHSEED=0` (saved in `metrics.json`). The LLM baseline files, with every prompt and answer, are in [data/synthetic/azure_baselines_llama3.1-8b/](../data/synthetic/azure_baselines_llama3.1-8b/README.md).

## Reproducing

```bash
# RBAC Role Permission Generator: every PA scenario on all 115 roles (about 18 hours on CPU; resumes if interrupted)
python semrbac/generator/run_scenarios.py --out outputs/generator/scenarios
# one PA scenario only (about 1 hour)
python semrbac/generator/run_scenarios.py --only rag-few-shot-similar__range --out outputs/generator/scenarios
# UA generator: every UA scenario on the released PA role maps (no PA generation needed); random and cluster methods
python semrbac/generator/run_ua_scenarios.py --scenarios data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b --out outputs/generator/scenarios_ua --no-llm
# the LLM UA method on chosen role maps
python semrbac/generator/run_ua_scenarios.py --scenarios data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b --out outputs/generator/scenarios_ua --methods llm --only ground-truth rag-few-shot-similar__range
# score saved PA role maps again (no model needed)
python semrbac/generator/run_scenarios.py --out outputs/generator/scenarios --revalidate --only rag-few-shot-similar__range
# recompute precision / recall / F1 of saved validation results from their matched pairs (no embedding)
python semrbac/generator/pipeline_validation.py data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b
# AWS: download the action catalogue for RAG (once; the knowledge base is built from it on first use)
python semrbac/generator/fetch_aws_actions.py
# AWS: the scenarios on the 20 AWS roles
python semrbac/generator/run_scenarios.py --platform aws --out outputs/generator/aws_scenarios
# AWS: the best setting with range 60-80
python semrbac/generator/run_scenarios.py --platform aws-large --out outputs/generator/aws_scenarios_80

# miner: modified metric, every embedding; without the coverage target; without clustering
PYTHONHASHSEED=0 python -m semrbac.miner --run modified_sbert modified_glove modified_fasttext modified_word2vec
PYTHONHASHSEED=0 python -m semrbac.miner --run modified_sbert_no_delta
PYTHONHASHSEED=0 python -m semrbac.miner --run modified_sbert_noclust modified_word2vec_noclust modified_glove_noclust modified_fasttext_noclust
# miner baseline: unmodified (coverage-only) metric
PYTHONHASHSEED=0 python -m semrbac.miner --run unmodified_sbert
# miner tables: cohesion of every saved roles file (miner runs and the released LLM baselines) with all four embeddings
python -m semrbac.evaluate.cohesion --embeddings sbert word2vec glove fasttext

# baselines: LLM and LLM with UPA (needs Ollama)
python -m semrbac.baselines --run llm llm_with_upa

# the LLM baselines scored from the saved answers (no model needed)
python -m semrbac.baselines --run llm --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm
python -m semrbac.baselines --run llm_with_upa --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm_with_upa
```

LLM answers can differ between machines and Ollama versions even with the same seed. The non-LLM numbers, and the LLM baselines scored from the saved answers, are exact.

```bash
# annotations under the mining encoder and a second encoder (all-mpnet-base-v2)
python -m semrbac.annotate --run azure aws azure_eval aws_eval
```
