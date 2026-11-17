"""
llm_upa.py  -  LLM-with-UPA baseline

LLM-with-UPA baseline: like llm.py, but the prompt also lists the permission
sets users actually hold (the UPA, one line per distinct set with its user
count). The LLM is asked for roles whose unions rebuild those sets without
giving anyone extra access - the same task the role miners solve.

For a batch of permissions, each user's set is cut down to that batch, and
identical sets are listed once.
"""

from collections import Counter
from typing import Dict, List, Set

from semrbac.baselines.llm import ROLE_FORMAT, permission_lines


def user_set_lines(names: List[str], ids: Dict[str, str], user_perms: Dict[str, Set[str]]) -> str:
    batch = set(names)
    counts = Counter(frozenset(perms & batch) for perms in user_perms.values() if perms & batch)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], sorted(ids[p] for p in kv[0])))
    lines = []
    for perms, n in ordered:
        id_list = sorted((ids[p] for p in perms), key=lambda s: int(s[1:]))
        lines.append(f"{n} user{'s' if n > 1 else ''}: {', '.join(id_list)}")
    return "\n".join(lines)


def build_upa_prompt(names: List[str], ids: Dict[str, str], text: Dict[str, str], platform: str,
                     user_perms: Dict[str, Set[str]]) -> str:
    return (
        f"You are an identity and access management expert designing roles for {platform}.\n\n"
        "Below is a list of permissions. Each line has an ID, the permission name and its description.\n"
        f"PERMISSIONS:\n{permission_lines(names, ids, text)}\n\n"
        "Below are the permission sets that users hold today. Each line gives how many users hold\n"
        "exactly that set, then the permission IDs.\n"
        f"USER PERMISSION SETS:\n{user_set_lines(names, ids, user_perms)}\n\n"
        "Design roles so that each user's permission set can be rebuilt as the union of a few roles,\n"
        "without giving any user a permission they do not hold. Use as few roles as possible,\n"
        "and prefer roles whose permissions belong together in meaning.\n\n"
        f"{ROLE_FORMAT}"
    )
