"""
llm.py  -  a language model groups the permissions into job-function roles.

"llm"          : the prompt lists the permissions (short ID, name, description) only.
"llm_with_upa" : the prompt also lists the UPA (user-permission assignment): the distinct
                 permission sets real users hold, with the number of users holding each, and asks
                 for roles whose unions rebuild those sets, the task the role miner solves.

Permissions get short IDs (P1, P2, ...) so the prompt stays short and the answer can be
checked. Catalogues larger than MAX_PERMISSIONS_PER_PROMPT are split into batches,
sorted by permission name. Every prompt and answer is saved (prompts/, responses/).

Saved answers: given a saved run folder, mine_llm reads its responses/ (and copies its
prompts/) instead of calling the model, so released results can be scored offline.
"""

import json
import os
import re
from collections import Counter
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd

PROMPT = """You are a cloud architect who designs role-based access control (RBAC).{platform}

Group the permissions below into roles, the way an administrator designs roles for job functions.
- Every role should serve one job function and hold permissions that belong together.
- A permission may appear in more than one role. Try to use every permission at least once.
- Use only the permission IDs listed below.

PERMISSIONS (ID: name - description):
{permissions}
{upa}
Answer with JSON only, in this form:
{{"roles": [{{"name": "short role name", "permissions": ["P1", "P2"]}}]}}"""

UPA_BLOCK = """
USERS' PERMISSION SETS (the permissions above that real users hold together; "N users" = how many hold exactly that set):
{sets}

Design roles so that each set above is the union of some of your roles, and no role contains a permission
that a user holding it would not already have.
"""


def batches(PD: pd.DataFrame, size: int) -> List[pd.DataFrame]:
    rows = PD.sort_values("Permission").reset_index(drop=True)
    return [rows.iloc[i:i + size] for i in range(0, len(rows), size)]


def build_prompt(batch: pd.DataFrame, ids: Dict[str, str], platform: str,
                 user_perms: Optional[Dict[str, Set[str]]] = None) -> str:
    lines = [f"{ids[p]}: {p} - {str(d).strip()}" for p, d in zip(batch["Permission"], batch["description"])]
    upa = ""
    if user_perms is not None:
        in_batch = set(batch["Permission"])
        counts = Counter(frozenset(held & in_batch) for held in user_perms.values() if held & in_batch)
        sets = [f"- {n} users: " + ", ".join(sorted((ids[p] for p in s), key=lambda x: int(x[1:])))
                for s, n in sorted(counts.items(), key=lambda kv: (-kv[1], sorted(kv[0])))]
        upa = UPA_BLOCK.format(sets="\n".join(sets))
    platform = f" The roles are for {platform.strip()}." if platform and platform.strip() else ""
    return PROMPT.format(platform=platform, permissions="\n".join(lines), upa=upa)


def call_llm(prompt: str, config) -> str:
    if config.LLM_BACKEND == "openai":
        from openai import OpenAI
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ValueError("LLM_BACKEND 'openai' needs OPENAI_API_KEY")
        reply = OpenAI(api_key=key).chat.completions.create(
            model=config.LLM_MODEL, temperature=config.LLM_TEMPERATURE, seed=config.LLM_SEED,
            response_format={"type": "json_object"}, messages=[{"role": "user", "content": prompt}])
        return reply.choices[0].message.content or ""
    import ollama
    reply = ollama.chat(model=config.LLM_MODEL, format="json", messages=[{"role": "user", "content": prompt}],
                        options={"temperature": config.LLM_TEMPERATURE, "seed": config.LLM_SEED,
                                 "num_ctx": config.LLM_CONTEXT_WINDOW})
    return reply["message"]["content"]


def parse_roles(text: str) -> Optional[List[dict]]:
    """-> [{"name", "permissions"}] or None if the answer is not usable JSON."""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        match = re.search(r"\{.*\}", text or "", re.S)
        try:
            data = json.loads(match.group(0)) if match else None
        except json.JSONDecodeError:
            data = None
    if isinstance(data, dict):
        data = data.get("roles", next((v for v in data.values() if isinstance(v, list)), None))
    if not isinstance(data, list):
        return None
    out = []
    for item in data:
        if isinstance(item, dict):
            perms = item.get("permissions") or item.get("ids") or []
            out.append({"name": str(item.get("name", "")).strip(), "permissions": [str(p).strip() for p in perms]})
    return out


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def mine_llm(PD: pd.DataFrame, config, out_dir: str,
             user_perms: Optional[Dict[str, Set[str]]] = None,
             saved_answers: Optional[str] = None) -> Tuple[List[frozenset], List[str], dict]:
    """-> (roles, role names, log). saved_answers: a saved run folder (with responses/) to use
    instead of calling the model."""
    prompts_dir, responses_dir = os.path.join(out_dir, "prompts"), os.path.join(out_dir, "responses")
    os.makedirs(prompts_dir, exist_ok=True)
    os.makedirs(responses_dir, exist_ok=True)
    PD = PD.dropna(subset=["Permission"])
    roles: List[frozenset] = []
    names: List[str] = []
    log = {"backend": config.LLM_BACKEND, "model": config.LLM_MODEL, "from_saved_answers": bool(saved_answers),
           "batches": 0, "unparseable_answers": 0, "unknown_ids": 0, "permissions_in_no_role": 0}
    for b, batch in enumerate(batches(PD, int(config.MAX_PERMISSIONS_PER_PROMPT)), 1):
        ids = {p: f"P{i}" for i, p in enumerate(batch["Permission"], 1)}
        back = {v: k for k, v in ids.items()}
        prompt = build_prompt(batch, ids, config.PLATFORM_NAME, user_perms)
        saved_prompt = os.path.join(saved_answers, "prompts", f"batch_{b}.txt") if saved_answers else ""
        if saved_prompt and os.path.isfile(saved_prompt):
            prompt = _read(saved_prompt)          # keep the prompt the answer was given to
        with open(os.path.join(prompts_dir, f"batch_{b}.txt"), "w", encoding="utf-8") as f:
            f.write(prompt)
        if saved_answers:
            answer = _read(os.path.join(saved_answers, "responses", f"batch_{b}.json"))
        else:
            print(f"  batch {b}: {len(batch)} permissions, asking {config.LLM_MODEL}...")
            answer = call_llm(prompt, config)
        with open(os.path.join(responses_dir, f"batch_{b}.json"), "w", encoding="utf-8") as f:
            f.write(answer)
        log["batches"] += 1
        parsed = parse_roles(answer)
        if parsed is None:
            log["unparseable_answers"] += 1
            parsed = []
        used = set()
        for item in parsed:
            perms = set()
            for pid in item["permissions"]:
                if pid in back:
                    perms.add(back[pid])
                else:
                    log["unknown_ids"] += 1
            role = frozenset(perms)
            if role and role not in roles:
                roles.append(role)
                names.append(item["name"] or f"Role {len(roles)}")
            used |= perms
        log["permissions_in_no_role"] += len(set(ids) - used)
    return roles, names, log
