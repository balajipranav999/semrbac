"""
SemRBAC: semantically-aware role mining and role generation.

    Role mining (miner side):
    semrbac.miner       the semantic role miner: modified, modified_no_delta and
                        unmodified (baseline) metrics, every embedding, command line
    semrbac.evaluate    coverage, Jaccard and cohesion for any set of roles

    Role generation (generator side):
    semrbac/generator/  the RBAC Role Permission Generator scripts (run as scripts, not imported)

    Other:
    semrbac.baselines   LLM and LLM-with-UPA baselines
    semrbac.shared      helpers shared by miner, baselines and evaluate
"""

__version__ = "1.0.1"
