# Datasheet: Azure RBAC dataset

Follows *Datasheets for Datasets* (Gebru et al., 2021).

## Motivation

- **Why was it created?** To study role mining and role generation when permissions carry natural-language meaning, not just opaque IDs.
- **Who created it?** The SemRBAC team (see `CITATION.cff`).

## Composition

| File | Rows | Columns | Content |
|---|---|---|---|
| `Azure_Permission_Assignment.csv` | 1,602 | `role`, `permission(action)`, `description` | Role-to-permission assignments for 115 Microsoft Entra built-in roles, covering 571 distinct permissions |
| `Azure_Roles_Description.csv` | 115 | `Role`, `Description` | One description per built-in role |
| `Azure_User_Assignment.csv` | 673 | `UserPrincipalName`, `DirectoryRoles` | One row per user. `UserPrincipalName` is an anonymised integer ID; `DirectoryRoles` is a comma-separated list of role names |
| `knowledge_base/graph-api.pdf` | n/a | n/a | Microsoft Graph API documentation, used as the generator's RAG source |
| `knowledge_base/knowledge_base_chunks.json` | n/a | n/a | Sentence chunks extracted from the PDF (chunk size 5, overlap 2) |
| `knowledge_base/knowledge_base_embeddings.npy` | n/a | n/a | `all-MiniLM-L6-v2` embeddings of those chunks |

Summary statistics (computed from the released files):

- 673 users, all with unique IDs; 671 have at least one role and 2 have none.
- 287 users hold more than one role; 1,271 user-role pairs in total.
- 58 of the 115 roles are assigned to at least one user. Every assigned role appears in the permission catalogue.
- 4 permission descriptions are each shared by two different permissions. Code that removes duplicates **by description** therefore silently drops 4 permissions; remove duplicates by permission name instead.

**Format notes:**
- User roles are packed into one comma-separated cell (`DirectoryRoles`); `load_data` splits them.
- Column names are kept as collected: `role`, `permission(action)`, `description`, `Role`, `Description`, `UserPrincipalName`, `DirectoryRoles`.

## Collection process

- **Role, permission and description text:** collected from the Microsoft Learn page "Microsoft Entra built-in roles".
- **User assignments:** anonymised user-role assignments; one row per user with the directory roles they hold.

## Preprocessing and anonymisation

- User principal names were replaced by integer IDs.
- One shared copy of the CSVs is used by the notebooks, the package and the generator.

## Uses

- **Intended:** benchmarking role-mining algorithms, role-quality and cohesion metrics, and LLM-based role generation.
- **Not intended:** re-identifying individuals, or drawing conclusions about any real organisation's security posture.

## Distribution

- Licence: CC BY 4.0 (see `LICENSE-DATA`). Third-party text keeps its own terms (see `THIRD_PARTY.md`).
- Integrity: check `SHA256SUMS` with `python scripts/checksums.py --verify`.

## Maintenance

See `GOVERNANCE.md`. Report errors through GitHub Issues. Corrections are released as new versions.
