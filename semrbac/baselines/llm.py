"""
llm.py  -  LLM baseline

LLM baseline: the LLM sees only the permissions and their descriptions (no user
data) and groups them into roles, the way an administrator would design
job-function roles.

Shared by llm_upa.py:
  permission_ids   short IDs (P1, P2, ...) so prompts stay short and answers are easy to check
  batches          large catalogues are split into batches by permission name
  ask_llm          one call to Ollama (local) or OpenAI; every prompt and answer is saved
  parse_roles      JSON answer -> roles, unknown IDs dropped and counted

Set REPLAY_DIR to a folder of saved answers to re-score a run without calling any LLM.
"""

import json
import os
import re
from typing import Dict, List, Optional, Tuple

import pandas as pd

ROLE_FORMAT = ('Answer with JSON only, in exactly this format:\n'
               '{"roles": [{"name": "<short role name>", "permissions": ["P1", "P2"]}]}')


# --- PERMISSION IDS AND BATCHES -----------------------------------------------

def permission_ids(descriptions: pd.DataFrame) -> Dict[str, str]:
    """Permission name -> short ID, in sorted name order."""
    return {p: f"P{i}" for i, p in enumerate(sorted(descriptions["Permission"]), 1)}


def batches(names: List[str], size: int) -> List[List[str]]:
    names = sorted(names)
    return [names[i:i + size] for i in range(0, len(names), size)] or [[]]


def permission_lines(names: List[str], ids: Dict[str, str], text: Dict[str, str]) -> str:
    return "\n".join(f"{ids[p]}: {p} - {text.get(p, '')}" for p in names)


# --- PROMPT -----------------------------------------------------------------------

def build_prompt(names: List[str], ids: Dict[str, str], text: Dict[str, str], platform: str) -> str:
    return (
        f"You are an identity and access management expert designing roles for {platform}.\n\n"
        "Below is a list of permissions. Each line has an ID, the permission name and its description.\n"
        "Group the permissions into roles, the way an administrator would define job-function roles.\n"
        "Put every permission in at least one role. A permission may appear in more than one role.\n\n"
        f"PERMISSIONS:\n{permission_lines(names, ids, text)}\n\n{ROLE_FORMAT}"
    )


# --- LLM CALL -----------------------------------------------------------------------

def ask_llm(prompt: str, config, name: str, out_dir: str) -> str:
    """Sends one prompt (or reads the saved answer from REPLAY_DIR). Saves prompt and answer."""
    os.makedirs(os.path.join(out_dir, "prompts"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "responses"), exist_ok=True)
    with open(os.path.join(out_dir, "prompts", f"{name}.txt"), "w", encoding="utf-8") as f:
        f.write(prompt)

    if config.REPLAY_DIR:
        with open(os.path.join(config.REPLAY_DIR, f"{name}.txt"), encoding="utf-8") as f:
            answer = f.read()
    elif config.LLM_BACKEND == "openai":
        if "OPENAI_API_KEY" not in os.environ:
            raise ValueError("LLM_BACKEND is 'openai' but OPENAI_API_KEY is not set.")
        from openai import OpenAI
        response = OpenAI().chat.completions.create(
            model=config.LLM_MODEL, temperature=config.LLM_TEMPERATURE, seed=config.LLM_SEED,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}])
        answer = response.choices[0].message.content
    else:
        import ollama
        options = {"temperature": config.LLM_TEMPERATURE, "num_ctx": config.LLM_CONTEXT_WINDOW}
        if config.LLM_SEED is not None:
            options["seed"] = config.LLM_SEED
        response = ollama.chat(model=config.LLM_MODEL, format="json", options=options,
                               messages=[{"role": "user", "content": prompt}])
        answer = response["message"]["content"]

    with open(os.path.join(out_dir, "responses", f"{name}.txt"), "w", encoding="utf-8") as f:
        f.write(answer)
    return answer


# --- ANSWER -> ROLES ------------------------------------------------------------------

def parse_roles(answer: str, ids: Dict[str, str]) -> Tuple[List[Tuple[str, frozenset]], dict]:
    """Reads {"roles": [{"name", "permissions"}]}; returns (named roles, parse notes)."""
    by_id = {v.upper(): k for k, v in ids.items()}
    notes = {"parsed": False, "unknown_ids": 0, "empty_roles": 0}
    match = re.search(r"\{.*\}", answer, flags=re.S)
    try:
        data = json.loads(match.group(0)) if match else {}
        notes["parsed"] = bool(match)
    except json.JSONDecodeError:
        data = {}
    roles = []
    for i, item in enumerate(data.get("roles", []) if isinstance(data, dict) else [], 1):
        if not isinstance(item, dict):
            continue
        found = set()
        for pid in item.get("permissions", []) or []:
            key = str(pid).strip().upper()
            if key in by_id:
                found.add(by_id[key])
            elif str(pid).strip() in ids:                      # the LLM wrote the name instead of the ID
                found.add(str(pid).strip())
            else:
                notes["unknown_ids"] += 1
        if found:
            roles.append((str(item.get("name") or f"Role {i}"), frozenset(found)))
        else:
            notes["empty_roles"] += 1
    return roles, notes


def merge(named_roles: List[Tuple[str, frozenset]]) -> Tuple[List[frozenset], List[str]]:
    """Drops exact duplicate roles (first name kept)."""
    seen: Dict[frozenset, str] = {}
    for name, role in named_roles:
        seen.setdefault(role, name)
    return list(seen), list(seen.values())


# --- BASELINE --------------------------------------------------------------------------

def mine_llm(descriptions: pd.DataFrame, config, out_dir: str,
             user_perms: Optional[Dict[str, set]] = None) -> Tuple[List[frozenset], List[str], dict]:
    """Runs the LLM baseline (user_perms=None) or the LLM-with-UPA baseline."""
    from semrbac.baselines.llm_upa import build_upa_prompt

    ids = permission_ids(descriptions)
    text = dict(zip(descriptions["Permission"], descriptions["description"].astype(str)))
    named: List[Tuple[str, frozenset]] = []
    log = {"batches": []}
    parts = batches(list(ids), config.MAX_PERMISSIONS_PER_PROMPT)
    for b, names in enumerate(parts, 1):
        if user_perms is None:
            prompt = build_prompt(names, ids, text, config.PLATFORM_NAME)
        else:
            prompt = build_upa_prompt(names, ids, text, config.PLATFORM_NAME, user_perms)
        print(f"  -> Batch {b}/{len(parts)}: {len(names)} permissions, {len(prompt)} characters")
        found, notes = parse_roles(ask_llm(prompt, config, f"batch_{b:02d}", out_dir), ids)
        named.extend(found)
        log["batches"].append({"batch": b, "permissions": len(names), "roles": len(found), **notes})
    roles, role_names = merge(named)
    log["permissions_in_no_role"] = len(set(ids) - set().union(*roles)) if roles else len(ids)
    return roles, role_names, log
