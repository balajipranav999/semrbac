# Datasheet: synthetic (LLM-generated) role catalogues

Follows *Datasheets for Datasets* (Gebru et al., 2021).

## Motivation

- **Purpose.** To publish the output of the RBAC Role Permission Generator (`semrbac/generator/`, with its optional UA generator) and its scores against real data, so the numbers can be checked without running an LLM. It is also usable data for people who need a realistic role catalogue and synthetic users but have no production tenant.
- **Creators.** The SemRBAC team (see `CITATION.cff`), using the generator in this repository.

## Composition

One folder per run, named `<dataset>_<method>_<model>`. Each folder has a run card (`README.md`) with every setting used.

| Folder | Content | LLM |
|---|---|---|
| [azure_generator-115-roles-all-scenarios_llama3.1-8b/](azure_generator-115-roles-all-scenarios_llama3.1-8b/README.md) | All 115 Azure roles, knowledge base = Entra action catalogue. RBAC Role Permission Generator: every strategy x the fixed, range and per-role-gt count rules, plus few-shot examples chosen by similar descriptions (`-similar`) or drawn without a seed (`-noseed`), 20 sub-folders; each is a role map for the UA generator (`run_ua_scenarios.py`) | `llama3.1:8b` (Ollama) |
| [aws_generator-20-roles-scenarios_llama3.1-8b/](aws_generator-20-roles-scenarios_llama3.1-8b/README.md) | All 20 AWS managed policies of `data/aws/`, counts sized for AWS policies (fixed 50, range 40-60, per-role-gt capped at 60). RBAC Role Permission Generator: all six strategies x per-role-gt, range and fixed, 18 sub-folders (see the run card) | `llama3.1:8b` (Ollama) |
| [aws_generator-20-roles-60-80_llama3.1-8b/](aws_generator-20-roles-60-80_llama3.1-8b/README.md) | The same 20 AWS policies with a larger count (range 60-80, `--platform aws-large`): rag-few-shot-similar only, 1 sub-folder | `llama3.1:8b` (Ollama) |
| [azure_baselines_llama3.1-8b/](azure_baselines_llama3.1-8b/) | The two LLM baselines (`semrbac/baselines/`): all 571 Azure permissions grouped into roles by the LLM, without and with the users' permission sets (UPA), with every prompt and answer. They give the "Baseline: LLM / LLM-with-UPA" row of the results. | `llama3.1:8b` (Ollama) |

Files in each PA scenario folder:

| File | Content |
|---|---|
| `drafts/<role>.txt` | The raw LLM permission draft for one role (free text, one permission per line) |
| `canonical_permission_namespace.csv` | The canonical permission vocabulary built from the drafts (`Permission Description`) |
| `final_role_permission_map.json` | Role -> permissions from the canonical namespace |
| `validation_results_<strategy>.json` | Per-role precision, recall and alignment against the real roles, plus summary metrics |
| `validation_report_<strategy>.pdf` | The same results as a readable report |

The scenario folders also have `generation_settings.json` and a `.prompt.txt` next to each draft. The baseline folders (`llm/`, `llm_with_upa/`) have `roles.json`, `role_names.json`, `jaccard.csv`, `metrics.json`, `llm_log.json`, `config.json`, `prompts/` and `responses/` (`llm_with_upa/` has no `prompts/`: they list the users' permission sets, which are not public) (see [semrbac/baselines/](../../semrbac/baselines/README.md#outputs)). All results are compared in [docs/results.md](../../docs/results.md).

The output of the original generator (before this release) is kept with its code in [legacy/RBAC_Generator/](../../legacy/RBAC_Generator/).

## Collection process

- All runs were made with the current code from `data/azure/` (and `data/aws/` for the AWS run) on one CPU-only machine (Ollama, `llama3.1:8b`, seed 42; generator temperature 0.1, baselines 0.0). Prompts contain only public role names, permission names and descriptions, and anonymous user permission sets, so no personal data is involved. Synthetic users are named `User_1`, `User_2`, ...; the real assignments are used only to choose how many users to make and to score the synthetic ones. The RBAC Role Permission Generator runs do not use the ground truth, except the `per-role-gt` scenarios, which are told the real number of permissions of each role. Paths inside the JSON files are relative to the repository root.
- LLM answers can differ between machines and Ollama versions even with a fixed seed. The numbers are computed from the saved answers: `python -m semrbac.baselines --run <llm or llm_with_upa> --saved-answers <its folder here>` scores the baselines from them without a model, and the generator scenarios can be re-validated from their role maps.

## Preprocessing

- The drafts, prompts, namespaces and role maps are exactly as the generator wrote them.
- The validation JSON files were rescored from their saved matched pairs when the precision / recall definition changed (`python semrbac/generator/pipeline_validation.py <folder>`; the pairs and their similarities are unchanged), and the PDF reports were rebuilt from them. Absolute paths in the JSON files were made relative to the repository root.

## Uses

- **Intended:** checking the generator's reported numbers; studying LLM role drafts and their errors; examples of synthetic role catalogues.
- **Not intended:** a ground truth for access decisions. Generated permissions can be wrong or missing.

## Distribution

- Licence: CC BY 4.0 (see `LICENSE-DATA`). Model outputs are subject to the model's licence terms (see `THIRD_PARTY.md`, Meta Llama 3.1 row).
- Integrity: check `SHA256SUMS` with `python -m pytest tests/test_data.py`.

## Maintenance

- New runs: copy the files the generator writes to `outputs/generator/` (including `generation_settings.json`) into a new folder here, add a run card, and add the new files to `SHA256SUMS`. For all scenarios at once, use `run_scenarios.py --out data/synthetic/<folder>`.
