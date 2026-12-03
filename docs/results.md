# Results

All numbers come from the code in this repository, run on the Azure data on one CPU-only machine with `llama3.1:8b` (Ollama, seed 42). The generated files are in [data/synthetic/](../data/synthetic/DATASHEET.md), so every number can be checked without running a model.

## RBAC Role Permission Generator

Synthetic RBAC data from role descriptions:

- the **RBAC Role Permission Generator** (role-permission assignment): a language model writes the permissions of each role from its description;
- optional add-on, the **UA generator** (user-role assignment): synthetic users are given the roles, and their permissions follow (UPA = UA x PA).

### RBAC Role Permission Generator (role-permission): every scenario on all 115 roles

A PA scenario is one prompting strategy x one count rule: 20 scenarios, each run on all 115 Azure roles and compared with their real permissions. Files: [data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b/](../data/synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b/README.md).

- **Strategies.** `zero-shot`: the role name and description only. `few-shot`: plus two example roles with a few of their permissions (never the role being generated). `rag`: plus the closest entries of a knowledge base of Microsoft Entra action descriptions (no role data). `rag-few-shot`: both. The example roles are drawn at random by default; `-similar`: the roles whose descriptions are closest in meaning; `-noseed`: drawn at random without a fixed seed, as in the original study.
- **Count rules.** `fixed`: 10 permissions per role. `range`: 5 to 20. `per-role-gt`: the real number of permissions of each role. Only `per-role-gt` reads the ground truth, so it is a reference setting, not a fair generation setting.

| Count rule | Strategy | Alignment | Match F1 | Precision | Recall | Generated per role | Keyword Jaccard | JS divergence |
|---|---|---|---|---|---|---|---|---|
| per-role-gt (reads the ground truth) | zero-shot | 0.4665 | 0.1803 | 100% | 80.9% | 8.35 | 0.2346 | 0.2717 |
| | few-shot | 0.4961 | 0.2166 | 100% | 79.7% | 7.55 | 0.3158 | 0.2232 |
| | few-shot-noseed | 0.4998 | 0.2046 | 100% | 77.1% | 6.83 | 0.2658 | 0.2341 |
| | few-shot-similar | 0.5196 | 0.2274 | 100% | 78.1% | 6.87 | 0.3514 | 0.2064 |
| | rag | 0.5577 | 0.3112 | 100% | 87.5% | 8.90 | 0.4706 | 0.1213 |
| | rag-few-shot | 0.5811 | 0.3388 | 100% | 85.9% | 8.31 | 0.4925 | 0.1081 |
| | rag-few-shot-noseed | 0.5814 | 0.3247 | 100% | 85.8% | 8.59 | 0.4925 | 0.1106 |
| | rag-few-shot-similar | **0.6027** | **0.3637** | 100% | 86.4% | 8.68 | **0.5385** | **0.0957** |
| range (5-20) | zero-shot | 0.4747 | 0.0870 | 52.6% | 84.9% | 12.81 | 0.2500 | 0.2968 |
| | few-shot | 0.5056 | 0.1135 | 58.6% | 83.5% | 10.70 | 0.2987 | 0.2434 |
| | few-shot-similar | 0.5591 | 0.1472 | 56.3% | 83.4% | 10.93 | 0.3514 | 0.2260 |
| | rag | 0.6260 | 0.1924 | 57.5% | 84.4% | 11.03 | 0.4706 | 0.1163 |
| | rag-few-shot | 0.6439 | 0.2130 | 60.9% | 84.0% | 9.90 | 0.4706 | 0.1101 |
| | rag-few-shot-similar | **0.6659** | **0.2513** | 62.3% | 82.2% | 9.43 | **0.5385** | **0.0965** |
| fixed (10) | zero-shot | 0.4722 | 0.0985 | 67.7% | 77.8% | 7.47 | 0.2658 | 0.2911 |
| | few-shot | 0.5121 | 0.1232 | 67.1% | 79.7% | 7.87 | 0.2821 | 0.2340 |
| | few-shot-similar | 0.5442 | 0.1539 | 66.2% | 79.0% | 7.77 | 0.3158 | 0.2167 |
| | rag | 0.6254 | 0.1933 | 63.2% | 81.4% | 8.65 | 0.5385 | 0.1087 |
| | rag-few-shot | 0.6547 | 0.2213 | 62.5% | 82.3% | 8.82 | 0.5152 | 0.1013 |
| | rag-few-shot-similar | **0.6619** | **0.2392** | 63.5% | 81.8% | 8.50 | **0.5625** | **0.0942** |

Real roles: 13.9 permissions on average (up to 213).

- **Measures.** Alignment is the mean similarity of the one-to-one matched pairs. Match F1 counts only pairs with similarity at least 0.7, so it penalises both missing and extra permissions. Precision and recall only count pairs. Keyword Jaccard is the overlap of the words used in the generated and real permissions; JS divergence compares their word distributions (lower is closer). "Generated per role" is counted after de-duplication into the shared namespace.
- **The knowledge base matters most.** Under every count rule: rag-few-shot > rag > few-shot > zero-shot. RAG raises alignment by 0.08-0.15 and more than halves the JS divergence. The knowledge base shares wording with the real catalogue (563 of 571 real descriptions appear in it) but says nothing about which action belongs to which role.
- **Similar examples beat random ones in every setting**: +0.007 to +0.054 alignment and +0.01 to +0.04 match F1 (rag-few-shot: 0.581 to 0.603, 0.644 to 0.666, 0.655 to 0.662). `rag-few-shot-similar` is the best setting under every count rule.
- **The seed of the example draw does not matter.** Drawn without a seed, few-shot gives 0.500 against 0.496 and rag-few-shot 0.581 against 0.581 (match F1 within 0.014), so the results do not depend on which random example roles are shown.
- **Count rules.** `range` and `fixed` agree within 0.011 alignment for the RAG strategies. `per-role-gt`: precision is 100% by construction (precision is matched pairs / generated permissions, with no similarity cut-off; told the real count, the model never writes a longer list). Its match F1 is highest (0.36 against 0.24-0.25 for the best setting) because the lists are short, but its alignment is lower (0.60 against 0.66-0.67).
- **Precision without the ground truth.** 48 of the 115 roles have fewer than 5 real permissions but get at least 5 in `range`, so their precision is 26-28% (rag-few-shot, rag-few-shot-similar). On the 67 roles with 5 or more real permissions, precision is 86-87%.
- **The hardest roles.** With the best setting (rag-few-shot-similar + range), 27 of the 115 roles have alignment below 0.5; the weakest are small or support roles (e.g. B2C IEF Policy Administrator, Directory Synchronization Accounts, SharePoint Administrator). Many real roles also hold generic permissions that their description does not suggest (read the Microsoft 365 admin center, manage service requests, read and configure service health).

### Optional UA generator (user-role): scenarios

A UA scenario is one role map x one UA method. [run_ua_scenarios.py](../semrbac/generator/run_ua_scenarios.py) runs them on any PA run folder (see Reproducing).

- **Role maps.** Any PA scenario above, or `ground-truth` (the real permissions of the 115 roles).
- **Users.** 671, as many as the Azure users who hold a role, with 1 to 3 roles each.
- **UA methods.** `random`: roles drawn uniformly (baseline). `cluster-spread` / `cluster-cohesive`: the roles are grouped by meaning, and a user's roles come from different groups / from one group. `llm`: a language model assigns the roles from their permissions.
- **Measures.** The synthetic user-role assignment is compared with the Azure user-role assignment data (Hamming similarity, Jaccard and cosine), and the semantic role miner is run on the synthetic UPA (coverage, Jaccard to the planted roles, cohesion).

## Role miner and baselines

All 671 Azure users with roles and the 528 permissions they hold. The **ground truth** is Azure's own 115 built-in roles, the `Role` column of `Azure_Permission_Assignment.csv`. Every method is scored against it with the same code ([semrbac/evaluate/](../semrbac/evaluate/README.md)), and the ground truth is scored the same way as a reference row.

- **Coverage** is the share of the real user-permission pairs that the roles rebuild. A user gets a role only if they hold all of its permissions.
- **Jaccard** is the mean similarity of each role to its closest ground-truth role.
- **Cohesion** is the closeness in meaning of the permissions within a role (Sentence-BERT). Single-permission roles get a cohesion of 1.0, so the column after it leaves them out.

| Method | Roles | Coverage | Jaccard | Cohesion | Cohesion, 2+ permissions | Single-permission roles |
|---|---|---|---|---|---|---|
| **Ground truth**: Azure's own roles (reference) | 115 | 100% | 1.0 | 0.4760 | 0.3913 | 16 |
| Semantic miner, modified metric, Standard | 47 | **92.57%** | 0.3600 | 0.7367 | 0.5580 | 19 |
| Semantic miner, modified metric, Global | 91 | 90.33% | 0.3433 | 0.6793 | 0.5831 | 21 |
| Baseline: unmodified (coverage-only) metric, Standard | 27 | 91.42% | **0.4065** | 0.4676 | 0.4676 | 0 |
| Baseline: unmodified (coverage-only) metric, Global | 23 | 90.33% | 0.3992 | 0.4510 | 0.4510 | 0 |
| Baseline: LLM (descriptions only) | 109 | 17.64% | 0.2578 | **0.7400** | **0.6502** | 28 |
| Baseline: LLM-with-UPA | 49 | 39.80% | 0.2831 | 0.5593 | 0.4733 | 8 |

- **Modified metric vs ground truth.** Even without single-permission roles (0.558-0.583), roles mined with the modified (semantic) metric are more cohesive than Azure's own roles, and they keep the same coverage as the coverage-only baseline.
  - Azure's roles score 0.476 with their 16 single-permission roles counted as 1.0, and 0.391 without them.
- **LLM baselines.** They make cohesive roles, but users seldom hold every permission of one, so coverage is low.
  - 42 of the LLM's roles and 22 of the LLM-with-UPA roles are held completely by nobody.
  - Listing the UPA (the users' permission sets) in the prompt more than doubles coverage.
- **File locations.** Miner runs use `PYTHONHASHSEED=0`, and the value is saved in `metrics.json`. The LLM baseline files, including every prompt and answer, are in [data/synthetic/azure_baselines_llama3.1-8b/](../data/synthetic/azure_baselines_llama3.1-8b/README.md).

## Role miner: embedding models and the coverage target

From the experiment notebooks (`MM_sbert`, `MM_sbert_experiments`, `MM_glove`, `MM_fasttext`, `MM_word2vec`): the same Azure data (671 users, 528 permissions, 35,505 user-permission pairs), modified metric, K = 5 permission clusters. The notebooks differ only in the embedding model and, for one, in the coverage target.

Cohesion is measured with the embedding of the same row, so compare it only with the ground-truth cohesion in that row, not across rows.

| Embedding | Coverage target | Strategy | Roles | Coverage | Jaccard | Cohesion | Ground-truth cohesion (same embedding) |
|---|---|---|---|---|---|---|---|
| Sentence-BERT (`all-MiniLM-L6-v2`) | 90% (δ = 0.1) | Standard | 47 | 92.57% | 0.3600 | 0.7367 | 0.4760 |
| | | Global | 91 | 90.33% | 0.3433 | 0.6793 | 0.4760 |
| Sentence-BERT | none | Standard | 117 | 99.98% | **0.4060** | 0.4863 | 0.4760 |
| | | Global | 124 | 99.98% | 0.3871 | 0.5333 | 0.4760 |
| GloVe (`glove-wiki-gigaword-100`) | 90% (δ = 0.1) | Standard | 35 | 91.50% | 0.2767 | 0.8831 | 0.8803 |
| | | Global | 72 | 90.28% | 0.2985 | 0.9418 | 0.8803 |
| FastText (`fasttext-wiki-news-subwords-300`) | 90% (δ = 0.1) | Standard | 31 | 91.75% | 0.2891 | 0.8747 | 0.8739 |
| | | Global | 27 | 90.55% | 0.3382 | 0.8627 | 0.8739 |
| Word2Vec (`word2vec-google-news-300`) | 90% (δ = 0.1) | Standard | 56 | 91.39% | 0.2855 | 0.8019 | 0.6515 |
| | | Global | 133 | 91.40% | 0.3458 | 0.7756 | 0.6515 |

- **Sentence-BERT separates the roles best.** With it, mined roles score 0.74 / 0.68 against 0.48 for Azure's own roles. GloVe and FastText average word vectors, so almost every pair of permission descriptions looks alike (ground truth 0.88 and 0.87), and they barely tell the mined roles from Azure's (0.88 vs 0.88, 0.87 vs 0.87). Word2Vec lies in between (0.80 vs 0.65).
- **The coverage target trades coverage for cohesion.** Without it, the miner keeps adding roles until almost every pair is covered (99.98%): it finds 117-124 roles that match Azure's roles more closely (Jaccard 0.41), but their cohesion (0.49-0.53) falls to about that of Azure's roles. With a 90% target it stops at 47-91 roles of much higher cohesion.
- **Code.** The Sentence-BERT (90%), GloVe and Word2Vec rows are reproduced exactly by `python -m semrbac.miner --run modified_sbert modified_glove modified_word2vec` (with `PYTHONHASHSEED=0`). For FastText and for the run without a coverage target, the current code selects a different number of roles; the numbers above are those of the notebooks.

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

# miner: modified metric (proposed) and unmodified metric (baseline), every embedding
PYTHONHASHSEED=0 python -m semrbac.miner --run modified_sbert modified_glove modified_fasttext modified_word2vec
PYTHONHASHSEED=0 python -m semrbac.miner --run unmodified_sbert unmodified_glove unmodified_fasttext unmodified_word2vec
PYTHONHASHSEED=0 python -m semrbac.miner --run modified_sbert_no_delta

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
