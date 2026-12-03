# Datasheet: Azure RBAC dataset

Follows *Datasheets for Datasets* (Gebru et al., 2021).

## Motivation

- **Purpose.** To study role mining and role generation when permissions carry natural-language meaning, not just opaque IDs.
- **Creators.** The SemRBAC team (see `CITATION.cff`).

## Composition

| File | Rows | Columns | Content |
|---|---|---|---|
| `Azure_Permission_Assignment.csv` | 1,602 | `role`, `permission(action)`, `description` | Role-to-permission assignments for 115 Microsoft Entra built-in roles, covering 571 distinct permissions. The ground truth |
| `Azure_Example_Roles.csv` | 1,602 | `role`, `permission(action)`, `description` | The generator's few-shot example roles: the same rows as `Azure_Permission_Assignment.csv` (identical checksum), kept as a separate file so the examples can be replaced without touching the ground truth. The role being generated is never shown as its own example |
| `Azure_Roles_Description.csv` | 115 | `Role`, `Description` | One description per built-in role |
| `Azure_Role_Permission_Counts.csv` | 115 | `role`, `count` | The number of permissions of each role in `Azure_Permission_Assignment.csv` (1,602 in total), without the permissions themselves. Read by the generator for per-role counts, so generation never opens the ground truth |
| `Azure_User_Assignment.csv` | 673 | `UserPrincipalName`, `DirectoryRoles` | One row per user. `UserPrincipalName` is an anonymised integer ID; `DirectoryRoles` is a comma-separated list of role names |
| `knowledge_base/entra_resource_actions.csv` | 913 | `action`, `description`, `namespace`, `privileged` | Catalogue of every Microsoft Entra resource action (61 namespaces), the source of the generator's default knowledge base. No role column: it does not say which role holds which action |
| `knowledge_base/entra_actions_chunks.json` | 913 | `name`, `text` | One entry per action: the action name and its description |
| `knowledge_base/entra_actions_embeddings.npy` | 913 | 384 | `all-MiniLM-L6-v2` embedding of each entry's `text` |
| `knowledge_base/graph-api.pdf` | n/a | n/a | Microsoft Graph API documentation, the source of the earlier knowledge base |
| `knowledge_base/knowledge_base_chunks.json` | 765 | `name`, `text` | Earlier knowledge base: one entry per permission of the PDF's permissions reference (name, display text, description) |
| `knowledge_base/knowledge_base_embeddings.npy` | 765 | 384 | `all-MiniLM-L6-v2` embedding of each entry's `text` |

Summary statistics (computed from the released files):

- 673 users, all with unique IDs; 671 have at least one role and 2 have none.
- 287 users list more than one role; 1,271 user-role pairs in total. 6 of them repeat a role already listed for the same user (always `Intune Administrator`), so there are 1,265 distinct pairs and 286 users with two or more distinct roles.
- The UPA built from these files (671 users x 528 held permissions) has 35,505 ones (density 0.100).
- 58 of the 115 roles are assigned to at least one user. Every assigned role appears in the permission catalogue.
- 4 permission descriptions are each shared by two different permissions. Code that removes duplicates **by description** therefore silently drops 4 permissions; remove duplicates by permission name instead.

**Format notes:**
- User roles are packed into one comma-separated cell (`DirectoryRoles`); `load_data` splits them.
- Column names are kept as collected: `role`, `permission(action)`, `description`, `Role`, `Description`, `UserPrincipalName`, `DirectoryRoles`.

## Collection process

- **Role, permission and description text:** collected from the Microsoft Learn page "Microsoft Entra built-in roles".
- **User assignments:** anonymised user-role assignments; one row per user with the directory roles they hold.
- **Knowledge base (default):** `entra_resource_actions.csv` was read from the Microsoft Graph API (`GET /roleManagement/directory/resourceNamespaces/{ns}/resourceActions`, read-only) by `semrbac/generator/fetch_entra_actions.py`, then turned into entries with `python semrbac/generator/main.py build-kb`. It contains all 571 actions of the ground truth plus 342 others, and 563 of the 571 descriptions are worded as in the ground truth. It gives the model the platform's vocabulary, but not role membership: which actions a role holds is not in it. Graph lists the consent actions `managePermissionGrantsForAll.{policy}` and `managePermissionGrantsForSelf.{policy}` once per permission grant policy of the signed-in tenant, including the tenant's own policies, whose ids can name the organisation; only Microsoft's built-in policies (`microsoft-...`) are kept. Version 1.0.0 removed 4 such tenant-specific entries (917 to 913); none was among the entries retrieved for any role, so every released generator prompt is unchanged. Refresh it with `az login` followed by `python semrbac/generator/fetch_entra_actions.py` (or set `GRAPH_TOKEN`).
- **Knowledge base (earlier):** `knowledge_base_chunks.json` was built from pages 1-336 of `graph-api.pdf` (the Graph permissions reference, `KB_MODE` `auto`). The PDF's "Microsoft Entra built-in roles" section, which lists the real role permissions, is not included. Its Graph scope wording differs from the Entra action wording, so RAG with it scored below few-shot.

## Preprocessing and anonymisation

- User principal names were replaced by integer IDs.
- One shared copy of the CSVs is used by the package and the generator.

## Uses

- **Intended:** benchmarking role-mining algorithms, role-quality and cohesion metrics, and LLM-based role generation.
- **Not intended:** re-identifying individuals, or drawing conclusions about any real organisation's security posture.

## Distribution

- Licence: CC BY 4.0 (see `LICENSE-DATA`). Third-party text keeps its own terms (see `THIRD_PARTY.md`).
- Integrity: check `SHA256SUMS` with `python -m pytest tests/test_data.py`.

## Maintenance

See `GOVERNANCE.md`. Report errors through GitHub Issues. Corrections are released as new versions.
