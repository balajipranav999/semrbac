"""
================================================================================
semrbac.evaluate  -  scores any set of roles the same way

The ground truth is Azure's own roles (the Role column of
data/azure/Azure_Permission_Assignment.csv). The three paper metrics are the
miner functions in semrbac/miner/common.py:
  coverage   create_reconstructed_upa   share of the (user, permission) pairs in
                                        the data rebuilt by roles users fully hold
  Jaccard    perform_jaccard_mapping    closest ground-truth role for each role, High/Medium/Low
  cohesion   calculate_role_cohesion    mean pairwise cosine similarity inside each role

  checks.py    sanity checks: single-permission roles, holder counts (under "extra")
  report.py    evaluate_roles(): all of the above in one call
  __main__.py  command line for scoring a saved roles file

    python -m semrbac.evaluate --roles my_roles.json --run quickstart_tfidf
================================================================================
"""
