"""
================================================================================
semrbac.baselines  -  LLM baselines: a language model designs the roles

A language model groups the permissions into roles. Two variants:

  llm            the prompt lists the permissions (name and description) only
  llm_with_upa   the prompt also lists the UPA (user-permission assignment):
                 the sets of permissions real users hold, and the number of users holding each

The roles are scored with semrbac.evaluate, like any other set of roles,
against the ground truth (Azure's own roles).

  llm.py         prompt, LLM call, answer parsing
  config.py      settings (Config) and the two runs (RUNS)
  __main__.py    command line

    python -m semrbac.baselines --run llm llm_with_upa
================================================================================
"""

BASELINES = ("llm", "llm_with_upa")
