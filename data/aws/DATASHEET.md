# Datasheet: AWS RBAC dataset

Follows *Datasheets for Datasets* (Gebru et al., 2021).

## Motivation

- **Purpose.** To give SemRBAC a second, independent cloud role catalogue next to Azure. This lets cohesion, purpose-alignment and generator results be compared across providers.
- **Creators.** The SemRBAC team (see `CITATION.cff`).

## Composition

| File | Rows | Columns | Content |
|---|---|---|---|
| `AWS_Permission_Assignment.csv` | 3,769 | `role`, `permission(action)`, `description` | Role-to-permission assignments for 20 AWS managed policies, covering 2,506 distinct IAM actions |
| `AWS_Role_Descriptions.csv` | 20 | `role`, `role_description` | The official description of each managed policy |
| `AWS_Role_Permission_Counts.csv` | 20 | `role`, `count` | Number of actions of each policy (sums to 3,769). The generator's `per-role-gt` count rule reads only this file, never the assignments |
| `knowledge_base/aws_service_actions.csv` | 23,884 | `action`, `description`, `service`, `access_level` | The whole IAM action catalogue (476 services) of the AWS Service Authorization Reference, for the generator's RAG strategies. It says what each action does, not which policy grants it |
| `knowledge_base/aws_actions_chunks.json`, `knowledge_base/aws_actions_embeddings.npy` | 23,884 | - | The same catalogue as entries (`name`, `text`, `context` = service prefix) and the Sentence-BERT vector (`all-MiniLM-L6-v2`) of each "service: description" text, built from the CSV on first use (not in the repository: the vectors take 37 MB) |

Here, "role" means an **AWS managed policy** (for example `AmazonS3ReadOnlyAccess`); AWS attaches policies to IAM users, groups and roles. Each `permission(action)` is an IAM action in `service:Action` form (for example `s3:GetObject`), and `description` is its "Grants permission to ..." text.

Summary statistics (computed from the released files):

- 20 policies covering 10 services, in read-only / full-access pairs: CloudFormation, CloudWatch, DynamoDB, EC2, IAM, Lambda, RDS, S3, SNS and SQS.
- 2,506 distinct actions from 37 IAM service prefixes. Full-access policies include actions of the services they depend on, such as `kms`, `logs` and `iam`.
- Permissions per policy range from 6 to 1,145 (median 99.5); `AmazonEC2FullAccess` alone has 1,145.
- 994 actions appear in more than one policy. There are no duplicate rows, and no action has two different descriptions.
- 102 actions share their description text with another action (51 shared texts). Code that removes duplicates **by description** would drop 51 actions; remove duplicates by action name instead (the miner and annotator already do).
- 8 of the 10 read-only policies are strict subsets of their full-access pair. The exceptions are `AWSLambda_ReadOnlyAccess` (7 actions not in `AWSLambda_FullAccess`) and `CloudWatchReadOnlyAccess` (33 actions not in `CloudWatchFullAccessV2`).
- **No user assignments.** The role miner needs users, so it does not run on this dataset. The annotator and the generator (few-shot) can.

## Collection process

- **Policy contents:** the actions granted by each AWS managed policy, from the AWS Managed Policy Reference. Wildcards (for example `s3:*`) are expanded into individual actions.
- **Action descriptions:** from the AWS Service Authorization Reference ("Actions, resources, and condition keys for ...").
- AWS updates managed policies over time, so later versions of a policy may grant different actions.
- **Knowledge base:** `semrbac/generator/fetch_aws_actions.py` reads every service page of the Service Authorization Reference. It is the AWS counterpart of the Azure knowledge base (the whole platform catalogue). 2,501 of the 2,506 actions of the policies are in it (the other 5, the `cloudwatch:*IngestionEndpoint*` actions, are not listed in the current reference), so, as on Azure, RAG gives the model the real wording of actions but no information on which actions a policy holds.

## Preprocessing

- One row per (policy, action) pair; no personal data.
- Column names match the Azure files (`role`, `permission(action)`, `description`), so the same code reads both. The role-description file uses `role, role_description`.

## Uses

- **Intended:** cross-provider comparison of role cohesion and purpose alignment (`semrbac/annotate/`), and LLM role generation and validation on a second catalogue (`python semrbac/generator/run_scenarios.py --platform aws` sets every file, the AWS knowledge base and counts sized for AWS policies; see `docs/results.md`).
- **Not suitable for:** role mining, since there is no user-assignment file.

## Distribution

- Licence: CC BY 4.0 for our compilation (see `LICENSE-DATA`). The policy and action text comes from AWS documentation and keeps its own terms (see `THIRD_PARTY.md`).
- Integrity: check `SHA256SUMS` with `python -m pytest tests/test_data.py`.

## Maintenance

See `GOVERNANCE.md`. Report errors through GitHub Issues. Corrections are released as new versions.
