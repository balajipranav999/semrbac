"""
================================================================================
semrbac.baselines  -  methods the semantic miner is compared against

All of them read the same data and are scored by the same semrbac.evaluate
code as the miner.

  syntactic.py  coverage-only delta_approx_rmp on the whole UPA: roles picked
                only by how many user-permission pairs they cover.
                No descriptions, no clusters.
  boolean.py    Boolean matrix factorisation. Roles may give users permissions
                they did not have (false positives).
  llm.py        an LLM groups the permissions into roles from their descriptions only.
  llm_upa.py    the same, but the LLM also sees which permission sets users hold (the UPA).
  config.py     all settings; JSON files in configs/baselines/ override them
  __main__.py   command line

    python -m semrbac.baselines --config configs/baselines/syntactic.json
================================================================================
"""

BASELINES = ("syntactic", "boolean", "llm", "llm_upa")
