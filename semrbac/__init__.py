"""
SemRBAC: semantically-aware role mining, role annotation and role generation.

    Role mining (miner side):
    semrbac.miner       the semantic role miner: modified, modified_no_delta and
                        unmodified (baseline) metrics, every embedding, command line
    semrbac.evaluate    coverage, Jaccard and cohesion for any set of roles

    Role generation (generator side):
    semrbac/generator/  the RBAC Role Permission Generator scripts (run as scripts, not imported)

    Other:
    semrbac.baselines   LLM and LLM-with-UPA baselines
    semrbac.annotate    cohesion, purpose alignment, tiers and flags for a role catalogue
    semrbac.shared      helpers shared by miner, baselines, evaluate, annotate
"""

__version__ = "1.0.1"
