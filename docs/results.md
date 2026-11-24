# Results

All numbers come from the code in this repository, run on the Azure data on one CPU-only machine with `llama3.1:8b` (Ollama, seed 42). The generated files are in [data/synthetic/](../data/synthetic/DATASHEET.md), so every number can be checked without running a model.

## Role generator

30 Azure roles (the first 30 of `Azure_Roles_Description.csv`), 5 to 20 permissions per role, generated and validated by [run_scenarios.py](../semrbac/generator/run_scenarios.py) with the same code as `main.py` and the web UI. The knowledge base is the catalogue of 917 Microsoft Entra actions (descriptions only, no role data); RAG shows the 25 closest entries. Files and settings: [data/synthetic/azure_generator-scenarios_llama3.1-8b/](../data/synthetic/azure_generator-scenarios_llama3.1-8b/README.md).

| Strategy | Alignment | Match F1 | Precision | Recall | Generated per role |
|---|---|---|---|---|---|
| few-shot | 0.5824 | 0.1295 | 57.0% | 84.3% | 9.50 |
| rag | 0.7142 | 0.2093 | 51.4% | 84.9% | 10.63 |
| rag-few-shot | 0.7284 | **0.2399** | 54.1% | 86.0% | 9.63 |

Real roles have 11.4 permissions on average.

- Alignment is the mean similarity of the one-to-one matched pairs. Match F1 counts only pairs with similarity at least 0.7, so it penalises both missing and extra permissions. Precision and recall only count pairs.
- **Precision versus the earlier ~100%.** Precision here is matched pairs / generated permissions, and it has no similarity cut-off, so it only measures list lengths.
  - The earlier runs told the model the real number of permissions of each role (count rule `per-role-gt`). De-duplication only removes permissions, so a list was never longer than the real one, and precision was 100% by construction.
  - These runs ask for 5-20 permissions and do not read the ground truth. 16 of the 30 roles have fewer than 5 real permissions (1.9 on average) but get about 9 generated, so their precision is about 20%. On the 14 roles with 5 or more real permissions, precision is 90-93%, and it is 100% wherever the list is not longer than the real one.
  - Match precision (pairs with similarity at least 0.7) is the measure of correctness.
- The knowledge base raises alignment from 0.58 (few-shot) to 0.71-0.73. It shares wording with the real catalogue (563 of 571 real descriptions appear in it) but says nothing about which action belongs to which role. RAG + few-shot has the best alignment and match F1.
- "Generated per role" is counted after de-duplication into the shared namespace.
- Other count rules (`per-role-gt`, `auto`, `fixed`) and all 115 roles: `run_scenarios.py` (see below).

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
# generator: the released 30-role run (about 1 hour on a 16-core CPU; resumes if interrupted)
python semrbac/generator/run_scenarios.py --roles 30 --only few-shot__range rag__range rag-few-shot__range --out outputs/generator/scenarios
# every strategy x count rule on all 115 roles (about 18 hours on CPU)
python semrbac/generator/run_scenarios.py --out outputs/generator/scenarios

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
