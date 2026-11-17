# Datasheet: synthetic (LLM-generated) role catalogues

Follows *Datasheets for Datasets* (Gebru et al., 2021).

## Motivation

- **Why was it created?** To show what the role generator (`semrbac/generator/`) produces and how it scores against a real catalogue, so the numbers can be checked without running an LLM. It is also usable data for people who need a realistic role catalogue but have no production tenant.
- **Who created it?** The SemRBAC team (see `CITATION.cff`), using the generator in this repository.

## Composition

One folder per generator run, named `<dataset>_<strategy>_<model>`. Each folder has a run card (`README.md`) with every setting used.

| Run | Roles | Strategy | LLM |
|---|---|---|---|
| [azure_rag-few-shot_llama3.1-8b/](azure_rag-few-shot_llama3.1-8b/) | 30 Azure roles (alphabetically first 30 of 115) | RAG + few-shot | `llama3.1:8b` (Ollama) |

Files in each run folder:

| File | Content |
|---|---|
| `drafts/<role>.txt` | The raw LLM permission draft for one role (free text, one permission per line) |
| `canonical_permission_namespace.csv` | The canonical permission vocabulary built from the drafts (`Permission Description`) |
| `final_role_permission_map.json` | Role -> permissions from the canonical namespace |
| `validation_results_<strategy>.json` | Per-role precision, recall and alignment against the real roles, plus summary metrics |
| `validation_report_<strategy>.pdf` | The same results as a readable report |

Summary of the released run (from `validation_results_rag-few-shot.json`):

- Mean precision 0.877, mean recall 0.662, mean alignment 0.501 over 30 roles.
- The canonical namespace has 10 permissions; the real catalogue uses 222 distinct permissions for the same 30 roles. Each generated permission is reused by 11.2 roles on average, against 1.54 in the real catalogue. This is the reuse gap the paper discusses.

## Collection process

- Produced by `semrbac/generator/` from `data/azure/`. Prompts contain only the public role names and descriptions, so no personal data is involved.
- Temperature, seed and run date were not recorded for this run.

## Preprocessing

- None. Files are exactly as the generator wrote them.

## Uses

- **Intended:** checking the generator's reported numbers; studying LLM role drafts and their errors; examples of synthetic role catalogues.
- **Not intended:** a ground truth for access decisions. Generated permissions can be wrong or missing.

## Distribution

- Licence: CC BY 4.0 (see `LICENSE-DATA`). Model outputs are subject to the model's licence terms (see `THIRD_PARTY.md`, Meta Llama 3.1 row).
- Integrity: check `SHA256SUMS` with `python scripts/checksums.py --verify`.

## Maintenance

- New runs: copy the files the generator writes to `outputs/generator/` into a new folder here, add a run card, and run `python scripts/checksums.py --write`.
