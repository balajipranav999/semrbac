"""
================================================================================
semrbac.baselines  -  the methods the semantic role miner is compared against

  unmodified     the miner with the original, coverage-only selection rule
                 (no language model; one run per embedding)
  llm            a language model groups the permissions into roles from their
                 names and descriptions only
  llm_with_upa   as llm, plus the UPA (user-permission assignment): the sets of
                 permissions real users hold, and the number of users holding each

All roles are scored exactly like the miner's roles, against the ground truth
(Azure's own roles).

  unmodified.py  the unmodified-metric selection (delta_approx_rmp, semantic_role_miner(_global))
  llm.py         prompt, LLM call, answer parsing
  config.py      settings (Config) and the runs (RUNS)
  __main__.py    command line

    python -m semrbac.baselines --run unmodified_sbert
    python -m semrbac.baselines --run llm llm_with_upa
================================================================================
"""

LLM_BASELINES = ("llm", "llm_with_upa")
BASELINES = ("unmodified",) + LLM_BASELINES
