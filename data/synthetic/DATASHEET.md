# Datasheet: synthetic (LLM-generated) role catalogues

Follows *Datasheets for Datasets* (Gebru et al., 2021).

## Motivation

- **Purpose.** To publish the output of the role generator (`semrbac/generator/`) and its scores against a real catalogue, so the numbers can be checked without running an LLM. It is also usable data for people who need a realistic role catalogue but have no production tenant.
- **Creators.** The SemRBAC team (see `CITATION.cff`), using the generator in this repository.

## Composition

One folder per run, named `<dataset>_<method>_<model>`. Each folder has a run card (`README.md`) with every setting used.

| Folder | Content | LLM |
|---|---|---|
| [azure_scenarios_llama3.1-8b/](azure_scenarios_llama3.1-8b/) | The role generator on the first 30 Azure roles (alphabetical), knowledge base = Entra action catalogue: few-shot, rag and rag-few-shot, 5-20 permissions per role (3 sub-folders) | `llama3.1:8b` (Ollama) |
| [azure_miner-baselines_llama3.1-8b/](azure_miner-baselines_llama3.1-8b/) | The two LLM baselines of the role miner (`semrbac/baselines/`): all 571 Azure permissions grouped into roles by the LLM, without and with the users' permission sets (UPA), with every prompt and answer. They give the "Baseline: LLM / LLM-with-UPA" row of the results. | `llama3.1:8b` (Ollama) |

Files in each generator run folder (in `azure_scenarios_llama3.1-8b/`, one level down per scenario):

| File | Content |
|---|---|
| `drafts/<role>.txt` | The raw LLM permission draft for one role (free text, one permission per line) |
| `canonical_permission_namespace.csv` | The canonical permission vocabulary built from the drafts (`Permission Description`) |
| `final_role_permission_map.json` | Role -> permissions from the canonical namespace |
| `validation_results_<strategy>.json` | Per-role precision, recall and alignment against the real roles, plus summary metrics |
| `validation_report_<strategy>.pdf` | The same results as a readable report |

The scenario folders also have `generation_settings.json` and a `.prompt.txt` next to each draft. The miner-baseline folders (`llm/`, `llm_with_upa/`) have `roles.json`, `role_names.json`, `jaccard.csv`, `metrics.json`, `llm_log.json`, `config.json`, `prompts/` and `responses/` (see [semrbac/baselines/](../../semrbac/baselines/README.md#outputs)). All results are compared in [docs/results.md](../../docs/results.md).

The output of the original generator (before this release) is kept with its code in [legacy/RBAC_Generator/](../../legacy/RBAC_Generator/).

## Collection process

- All runs were made with the current code from `data/azure/` on one CPU-only machine (Ollama, `llama3.1:8b`, seed 42; generator temperature 0.1, baselines 0.0). Prompts contain only public role names, permission names and descriptions, and anonymous user permission sets, so no personal data is involved. The generator runs do not use the ground truth: the number of permissions per role is a range (5-20). Paths inside the JSON files are relative to the repository root.
- LLM answers can differ between machines and Ollama versions even with a fixed seed. The numbers are computed from the saved answers: `python -m semrbac.baselines --run <llm or llm_with_upa> --saved-answers <its folder here>` scores the miner baselines from them without a model, and the generator scenarios can be re-validated from their role maps.

## Preprocessing

- None. Files are exactly as the generator wrote them.

## Uses

- **Intended:** checking the generator's reported numbers; studying LLM role drafts and their errors; examples of synthetic role catalogues.
- **Not intended:** a ground truth for access decisions. Generated permissions can be wrong or missing.

## Distribution

- Licence: CC BY 4.0 (see `LICENSE-DATA`). Model outputs are subject to the model's licence terms (see `THIRD_PARTY.md`, Meta Llama 3.1 row).
- Integrity: check `SHA256SUMS` with `python -m pytest tests/test_data.py`.

## Maintenance

- New runs: copy the files the generator writes to `outputs/generator/` (including `generation_settings.json`) into a new folder here, add a run card, and add the new files to `SHA256SUMS`. For all scenarios at once, use `run_scenarios.py --out data/synthetic/<folder>`.
