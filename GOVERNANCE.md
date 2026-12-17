# Governance

## Maintainers

SemRBAC is maintained by the SemRBAC team (faculty and student members) at
BITS Pilani, Hyderabad Campus. The faculty maintainers are Barsha Mitra and
Prajna Upadhyay. At least one faculty member is always a maintainer, so the
project does not depend on students who graduate. Contact the team through
GitHub Issues.

## Decision process

- Routine changes (bug fixes, docs) need approval from one maintainer on the pull request.
- Changes to released data, results, metrics or licences need approval from a faculty maintainer and a new version (see below).
- Disagreements are settled by the lead maintainer.

## Versioning and releases

- Semantic versioning: `MAJOR.MINOR.PATCH`.
- Any change to data or results produces a new release, a `CHANGELOG.md` entry and updated `SHA256SUMS`.

## Accepting a new dataset

A new dataset is accepted only if it comes with:

1. A datasheet (use `data/azure/DATASHEET.md` as a template).
2. Written proof that it may be shared publicly under CC BY 4.0 (or a compatible licence).
3. A description of the anonymisation method, and of the basis (for example, consent) on which it was collected.
4. Checksums added to `SHA256SUMS`.

## Support

The maintainers keep the repository and the demo working after
publication. When a student maintainer graduates, they hand over to another
team member.

## Hosted demos

| App | Link |
|---|---|
| RBAC-NLP | <https://rbac-nlp.streamlit.app/> |
| RBAC Role Permission Generator | <https://rbacgenerator.streamlit.app/> |

The local demo (`demo/app.py`) works without these apps.
