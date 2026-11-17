"""
syntactic.py  -  syntactic baseline

The classic, purely syntactic role miner: the coverage-only delta_approx_rmp
of the UM_ notebooks (FastMiner candidates, then greedy selection by area /
uncovered pairs) run ONCE on the whole UPA. Permission descriptions are never
looked at and nothing is clustered.

(The miner configs called unmodified_*.json run the same function, but inside
each semantic cluster.)
"""

from typing import Dict, List, Set

from semrbac.miner.unmodified import delta_approx_rmp


def mine_syntactic(user_perms: Dict[str, Set[str]], delta: float = 0.1) -> List[frozenset]:
    """user -> permission set  ->  roles, with the coverage-only delta_approx_rmp(upa, delta)."""
    return delta_approx_rmp(user_perms, delta)
