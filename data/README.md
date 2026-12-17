# data/

Everything SemRBAC reads. Released under [CC BY 4.0](../LICENSE-DATA). Each folder has a **datasheet** (source, contents, known limits) and a **SHA256SUMS** file (see [Checksums in plain words](#checksums-in-plain-words) below).

| Folder | Contents | Datasheet |
|---|---|---|
| [azure/](azure/) | Microsoft Entra (Azure AD) built-in roles: 115 roles, 571 permissions with descriptions, and which of 673 users hold which roles | [azure/DATASHEET.md](azure/DATASHEET.md) |
| [aws/](aws/) | 20 AWS managed policies (used as roles), 2,506 IAM actions with descriptions. No user data. | [aws/DATASHEET.md](aws/DATASHEET.md) |
| [synthetic/](synthetic/) | Saved LLM outputs (`llama3.1:8b`) behind the reported numbers: the RBAC Role Permission Generator on all 115 Azure roles in every scenario, and the two LLM baselines of the miner, with every prompt and answer | [synthetic/DATASHEET.md](synthetic/DATASHEET.md) |

## The files

### azure/

| File | One row is | Columns |
|---|---|---|
| `Azure_Permission_Assignment.csv` | one permission in one role | `role`, `permission(action)`, `description`. The ground truth |
| `Azure_Example_Roles.csv` | one permission in one example role | Same rows as `Azure_Permission_Assignment.csv`; the generator's few-shot examples, a separate file so they can be replaced without touching the ground truth |
| `Azure_Role_Permission_Counts.csv` | one role | `role`, `count`: the number of rows of each role in `Azure_Permission_Assignment.csv`, without the permissions. The generator's per-role counts |
| `Azure_Roles_Description.csv` | one role | `Role`, `Description` (the empty trailing columns are in the source) |
| `Azure_User_Assignment.csv` | one user | Not in the public repository; available on request (see [Azure_User_Assignment.README.md](azure/Azure_User_Assignment.README.md)). Columns `UserPrincipalName` (an anonymous number), `DirectoryRoles` (comma-separated roles) |
| `knowledge_base/entra_resource_actions.csv` | one Entra action | `action`, `description`, `namespace`, `privileged`; read from the Graph API, no role column. Source of the generator's default knowledge base |
| `knowledge_base/entra_actions_chunks.json` | one action | `name` (e.g. `microsoft.directory/users/password/update`), `text` (description) |
| `knowledge_base/entra_actions_embeddings.npy` | | One Sentence-BERT vector per entry, same order |
| `knowledge_base/graph-api.pdf` | | Microsoft Graph documentation, the source of the earlier knowledge base |
| `knowledge_base/knowledge_base_chunks.json`, `knowledge_base_embeddings.npy` | one Graph permission | Earlier knowledge base: `name` (e.g. `User.Read.All`), `text`, from the PDF's permissions reference (pages 1-336) |

Used by: annotator (run `azure`), miner, evaluate, generator.

### aws/

| File | One row is | Columns |
|---|---|---|
| `AWS_Permission_Assignment.csv` | one action in one policy | `role`, `permission(action)`, `description` |
| `AWS_Role_Descriptions.csv` | one policy | `role`, `role_description` |
| `AWS_Role_Permission_Counts.csv` | one policy | `role`, `count` (number of actions; the generator's `per-role-gt` reads only this) |
| `knowledge_base/aws_service_actions.csv` | one IAM action of any AWS service (23,884) | `action`, `description`, `service`, `access_level` |

Used by: the annotator (run `aws`) and the generator (`python semrbac/generator/run_scenarios.py --platform aws`, which sets every file, the knowledge base and counts sized for AWS policies). The miner needs user data, so it runs on Azure only.

### synthetic/azure_generator-115-roles-all-scenarios_llama3.1-8b/

All 115 Azure roles. **RBAC Role Permission Generator** (role-permission): every prompting strategy under the `fixed`, `range` and `per-role-gt` count rules, 20 scenarios, one sub-folder each (`<strategy>__<count rule>`). Each is a role map the **UA generator** (user-role) can give to synthetic users (`run_ua_scenarios.py`). These are the RBAC Role Permission Generator numbers in [docs/results.md](../docs/results.md); the run card lists every setting. Each scenario sub-folder has:

| File | Contents |
|---|---|
| `drafts/<role>.txt`, `drafts/<role>.prompt.txt` | The raw LLM answer for each role, and the exact prompt sent |
| `canonical_permission_namespace.csv` | The de-duplicated list of permissions the LLM produced |
| `final_role_permission_map.json` | Generated role -> permissions, mapped onto that list |
| `generation_settings.json` | Every setting of the run |
| `validation_results_<strategy>.json` | Scores against the real Azure roles (precision, recall, alignment, ...) |
| `validation_report_<strategy>.pdf` | The same, as a readable report |

You can inspect these runs without installing anything or calling an LLM.

### synthetic/azure_baselines_llama3.1-8b/

The two LLM baselines: the LLM is given all Azure permissions and asked to group them into roles, either from the descriptions alone (`llm/`) or also with the permission sets users hold (`llm_with_upa/`). These are the "Baseline: LLM / LLM-with-UPA" row of the role-mining results. Every answer is saved, and every prompt of `llm/` (the `llm_with_upa/` prompts list the users' permission sets and are not public), so `python -m semrbac.baselines --run llm --saved-answers data/synthetic/azure_baselines_llama3.1-8b/llm` rebuilds and scores the roles without a model, and the tests check that this gives exactly the published roles. The run card has the settings; the numbers are in [docs/results.md](../docs/results.md).

## Checksums in plain words

**Definition.** A checksum is a fingerprint of a file: a 64-character code computed from every byte in it. The same file always gives the same code. Change one comma and the code is completely different. Each `SHA256SUMS` file lists the code of every file in its folder, like this:

```
d7a3e2e55af799d7cd1c393a434c8169fec484d23cb62978327a9b34cdf3a7f0  Azure_Permission_Assignment.csv
1c4aa41b5c11d74fd0e3746fb8551c9543525b2ec17f017bb4de373c7386a806  Azure_Roles_Description.csv
```

**Purpose.** Results only mean something if everyone uses the same data. A file can change without anyone noticing: a spreadsheet program re-saves a CSV, a download is cut short, someone fixes a typo. The checksum shows it straight away.

**Verification.** From the repository root:

```bash
python -m pytest tests/test_data.py
```

The test recomputes the code of every listed file and compares it with `SHA256SUMS`. A pass means every file is byte-for-byte the released version. A failure names the file that is `changed` or `missing`: download it again (or undo your edit). The files use the standard format, so on Linux and macOS `sha256sum -c SHA256SUMS` inside a data folder gives the same check.

**Intentional data changes** (maintainers only): edit the data, recompute the line of each changed file in `SHA256SUMS` (`sha256sum <file>`), add a `CHANGELOG.md` entry, and release a new version. The datasheets and README files are not checksummed, so fixing their text needs no checksum update.

## Adding a dataset

See [GOVERNANCE.md](../GOVERNANCE.md#accepting-a-new-dataset): a datasheet, permission to share it, the anonymisation method, and its checksums.
