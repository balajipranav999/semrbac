# Governance

## Maintainers

SemRBAC is maintained by the SemRBAC team (faculty and student members). At
least one faculty member is always a maintainer, so the project does not depend
on students who graduate. Contact the team through GitHub Issues.

## How decisions are made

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
3. A description of how it was anonymised, and on what basis (for example, consent) it was collected.
4. Checksums added to `SHA256SUMS`.

## Support

The maintainers keep the repository and the Colab quick start working after
publication. When a student maintainer graduates, they hand over to another
team member.

## Hosted demos

| App | Link |
|---|---|
| RBAC-NLP | <https://rbac-nlp.streamlit.app/> |
| Role generator | <https://rbacgenerator.streamlit.app/> |

The Colab quick start (`notebooks/quickstart.ipynb`) and the local demo (`demo/app.py`) work without these apps.
