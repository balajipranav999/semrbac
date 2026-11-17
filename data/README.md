# data/

Everything SemRBAC reads. Released under [CC BY 4.0](../LICENSE-DATA). Each folder has a **datasheet** (where the data came from, what is in it, known limits) and a **SHA256SUMS** file (see [Checksums in plain words](#checksums-in-plain-words) below).

| Folder | What it is | Datasheet |
|---|---|---|
| [azure/](azure/) | Microsoft Entra (Azure AD) built-in roles: 115 roles, 571 permissions with descriptions, and which of 673 users hold which roles | [azure/DATASHEET.md](azure/DATASHEET.md) |
| [aws/](aws/) | 20 AWS managed policies (used as roles), 2,506 IAM actions with descriptions. No user data. | [aws/DATASHEET.md](aws/DATASHEET.md) |
| [synthetic/](synthetic/) | A role catalogue written by an LLM (llama3.1:8b, RAG + few-shot) with the role generator, and its validation against the real Azure roles | [synthetic/DATASHEET.md](synthetic/DATASHEET.md) |

## The files

### azure/

| File | One row is | Columns |
|---|---|---|
| `Azure_Permission_Assignment.csv` | one permission in one role | `role`, `permission(action)`, `description` |
| `Azure_Roles_Description.csv` | one role | `Role`, `Description` (the empty trailing columns are in the source) |
| `Azure_User_Assignment.csv` | one user | `UserPrincipalName` (an anonymous number), `DirectoryRoles` (comma-separated roles) |
| `knowledge_base/graph-api.pdf` | | Microsoft Graph documentation, the source for the generator's RAG |
| `knowledge_base/knowledge_base_chunks.json`, `knowledge_base_embeddings.npy` | | That PDF split into text chunks, and one SBERT vector per chunk |

Used by: annotator (`configs/annotate/azure.json`), miner, baselines, evaluate, generator.

### aws/

| File | One row is | Columns |
|---|---|---|
| `AWS_Permission_Assignment.csv` | one action in one policy | `role`, `permission(action)`, `description` |
| `AWS_Role_Descriptions.csv` | one policy | `role`, `role_description` |

Used by: the annotator (`configs/annotate/aws.json`). The miner and baselines need user data, so they run on Azure only. The generator reads Azure files by default; to run it on AWS, change its two CSV paths in `semrbac/generator/config.py`.

### synthetic/azure_rag-few-shot_llama3.1-8b/

| File | What it is |
|---|---|
| `drafts/<role>.txt` | What the LLM wrote for each role, before clean-up |
| `canonical_permission_namespace.csv` | The de-duplicated list of permissions the LLM produced |
| `final_role_permission_map.json` | Generated role -> permissions, mapped onto that list |
| `validation_results_rag-few-shot.json` | Scores against the real Azure roles (precision, recall, alignment, ...) |
| `validation_report_rag-few-shot.pdf` | The same, as a readable report |

You can inspect this run without installing anything or calling an LLM. Produced by the generator (`semrbac/generator/main.py`) with its default settings: RAG + few-shot, `llama3.1:8b`.

## Checksums in plain words

**What.** A checksum is a fingerprint of a file: a 64-character code computed from every byte in it. The same file always gives the same code. Change one comma and the code is completely different. Each `SHA256SUMS` file lists the code of every file in its folder, like this:

```
d7a3e2e55af799d7cd1c393a434c8169fec484d23cb62978327a9b34cdf3a7f0  Azure_Permission_Assignment.csv
1c4aa41b5c11d74fd0e3746fb8551c9543525b2ec17f017bb4de373c7386a806  Azure_Roles_Description.csv
```

**Why.** Results only mean something if everyone uses the same data. A file can change without anyone noticing: a spreadsheet program re-saves a CSV, a download is cut short, someone fixes a typo. The checksum shows it straight away.

**How to check.** One command, from the repository root:

```bash
python scripts/checksums.py --verify
```

```
OK  data\azure (6 files)
OK  data\aws (2 files)
OK  data\synthetic (34 files)

All data files are exactly the released versions.
```

| You see | It means | What to do |
|---|---|---|
| `OK` | Every file is byte-for-byte the released one | Nothing |
| `CHANGED <file>` | The file is different from the released one | Download it again (or undo your edit) |
| `MISSING <file>` | The file is not there | Download it again |
| `UNLISTED <file>` | An extra file is in the folder | Fine for your own files; it is not part of the release |

**When the data changes on purpose** (maintainers only): edit the data, run `python scripts/checksums.py --write` to update the checksums, add a `CHANGELOG.md` entry, and release a new version. The datasheets and README files are not checksummed, so fixing their text needs no checksum update.

## Adding a dataset

See [GOVERNANCE.md](../GOVERNANCE.md#accepting-a-new-dataset): a datasheet, permission to share it, how it was anonymised, and its checksums.
