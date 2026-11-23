"""
SemRBAC: semantically-aware role mining, role annotation and role generation.

    semrbac.data        shared settings loader, CSV readers and embeddings for the annotator
    semrbac.annotate    cohesion, purpose alignment, tiers and flags for a role catalogue
    semrbac.miner       the semantic role miner (FastMiner, delta-approx, clustering,
                        evaluation) and its command line
    semrbac.baselines   the unmodified (coverage-only) metric and the LLM baselines
    semrbac.evaluate    coverage, Jaccard and cohesion for any set of roles, plus extra checks
    semrbac/generator/  the LLM role generator scripts (run as scripts, not imported)
"""

__version__ = "1.0.0"
