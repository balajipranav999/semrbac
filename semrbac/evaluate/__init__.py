"""
================================================================================
semrbac.evaluate  -  scores any set of roles the same way

The three paper metrics are the miner functions in semrbac/miner/common.py:
  coverage   create_reconstructed_upa   share of the (user, permission) pairs in
                                        the data that the roles rebuild
  Jaccard    perform_jaccard_mapping    closest real role for each role, High/Medium/Low
  cohesion   calculate_role_cohesion    mean pairwise cosine similarity inside each role

Extra checks, reported separately under "extra":
  coverage.py  assign_roles, reconstruction: false positives for methods that
               decide themselves who gets a role (Boolean and LLM baselines)
  checks.py    single-permission roles and holder counts
  report.py    evaluate_roles(): all of the above in one call
  __main__.py  command line for scoring a saved roles file

    python -m semrbac.evaluate --roles my_roles.json --config configs/evaluate/quickstart_tfidf.json
================================================================================
"""
