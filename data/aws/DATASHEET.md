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

## Preprocessing

- One row per (policy, action) pair; no personal data.
- Column names match the Azure files (`role`, `permission(action)`, `description`), so the same code reads both. The role-description file uses `role, role_description`.

## Uses

- **Intended:** cross-provider comparison of role cohesion and purpose alignment (`semrbac/annotate/`), and LLM role generation and validation on a second catalogue (the generator reads Azure files by default; point `ROLES_FILE`, `EXAMPLES_FILE` and `GROUND_TRUTH_FILE` in `semrbac/generator/config.py` at these files, set `PLATFORM_NAME` to `AWS IAM`, and use `zero-shot` or `few-shot`, since the bundled knowledge base is Microsoft Graph documentation).
- **Not suitable for:** role mining, since there is no user-assignment file.

## Distribution

- Licence: CC BY 4.0 for our compilation (see `LICENSE-DATA`). The policy and action text comes from AWS documentation and keeps its own terms (see `THIRD_PARTY.md`).
- Integrity: check `SHA256SUMS` with `python -m pytest tests/test_data.py`.

## Maintenance

See `GOVERNANCE.md`. Report errors through GitHub Issues. Corrections are released as new versions.
