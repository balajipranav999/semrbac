"""
================================================================================
utils_data.py  -  reading the input files, the knowledge base and LLM replies

Column names are matched case-insensitively, so CSVs from any platform work:
  roles file           role name, description[, count]  (first two columns if unnamed)
  role-permission file role, [permission id], description (examples and ground truth)
================================================================================
"""

import json
import os
import re

import numpy as np
import pandas as pd

ROLE_COLUMNS = ("role", "role name", "rolename", "role_name")
ROLE_TEXT_COLUMNS = ("description", "role_description", "role description")
PERMISSION_TEXT_COLUMNS = ("description", "permission description", "permission_description")
COUNT_COLUMNS = ("count", "permissions", "permission count", "permission_count", "number of permissions",
                 "num_permissions", "n_permissions")


def _column(df, candidates, default_index):
    lower = {str(c).lower().strip(): c for c in df.columns}
    for name in candidates:
        if name in lower:
            return lower[name]
    return df.columns[default_index]


def load_role_descriptions(path):
    """Roles file -> {role name: description}, in file order."""
    df = pd.read_csv(path)
    role_col = _column(df, ROLE_COLUMNS, 0)
    text_col = _column(df, ROLE_TEXT_COLUMNS, 1)
    df = df[[role_col, text_col]].dropna()
    return {str(r).strip(): str(d).strip() for r, d in zip(df[role_col], df[text_col])}


def load_role_counts(path):
    """Roles file -> {role name: number of permissions} from its count column; {} if it has none."""
    df = pd.read_csv(path)
    lower = {str(c).lower().strip(): c for c in df.columns}
    count_col = next((lower[name] for name in COUNT_COLUMNS if name in lower), None)
    if count_col is None:
        return {}
    role_col = _column(df, ROLE_COLUMNS, 0)
    counts = pd.to_numeric(df[count_col], errors="coerce")
    return {str(r).strip(): int(n) for r, n in zip(df[role_col], counts) if pd.notna(n) and n > 0}


def ground_truth_counts(path):
    """Role-permission file -> {role name: number of permissions}. Only the counts are read."""
    return {role: len(perms) for role, perms in load_role_permissions(path).items()}


def load_role_permissions(path):
    """Role-permission file -> {role name: [permission description, ...]}.
    The description column is used because the generator writes descriptions."""
    df = pd.read_csv(path)
    role_col = _column(df, ROLE_COLUMNS, 0)
    text_col = _column(df, PERMISSION_TEXT_COLUMNS, -1)
    df = df[[role_col, text_col]].dropna()
    roles = {}
    for role, text in zip(df[role_col], df[text_col]):
        roles.setdefault(str(role).strip(), []).append(str(text).strip())
    return roles


def load_role_map(path):
    """Generated role map (JSON {role: [permissions]})."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


UA_USER_COLUMNS = ("userprincipalname", "user", "user_id", "user id", "username", "user name")
UA_ROLE_COLUMNS = ("directoryroles", "roles", "role", "role name", "role_name")


def load_user_assignments(path):
    """User-assignment file -> {user: [roles]}, in file order, without duplicates.

    Accepted layouts (column names case-insensitive):
      long   user, roles     roles comma-separated in one cell (Azure_User_Assignment.csv,
                             UserPrincipalName/DirectoryRoles) or one row per user-role pair
      wide   user, <role>... a 0/1 matrix with one column per role (ua_matrix.csv)
    """
    df = pd.read_csv(path)
    user_col = _column(df, UA_USER_COLUMNS, 0)
    others = [c for c in df.columns if c != user_col]
    if len(others) > 1 and all(pd.to_numeric(df[c], errors="coerce").fillna(-1).isin([0, 1]).all() for c in others):
        return {str(u).strip(): [str(r).strip() for r in others if int(row[r]) == 1]
                for u, (_, row) in zip(df[user_col], df[others].iterrows())}
    role_col = _column(df, UA_ROLE_COLUMNS, -1)
    assignments = {}
    for user, cell in zip(df[user_col], df[role_col]):
        roles = assignments.setdefault(str(user).strip(), [])
        if pd.isna(cell):
            continue
        for role in str(cell).replace('"', "").split(","):
            role = role.strip()
            if role and role.lower() not in ("nan", "none") and role not in roles:
                roles.append(role)
    return assignments


def save_json(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, default=str)


def safe_filename(name):
    return re.sub(r'[<>:"/\\|?*]+', "_", name).strip() or "role"


# =============================================================================
# KNOWLEDGE BASE
# =============================================================================

def load_knowledge_base(chunks_file, embeddings_file):
    """-> (entries, embeddings). Entries are {"name", "text"}; plain strings from
    older knowledge bases are accepted too."""
    with open(chunks_file, encoding="utf-8") as f:
        entries = json.load(f)
    entries = [e if isinstance(e, dict) else {"name": None, "text": str(e)} for e in entries]
    embeddings = np.load(embeddings_file)
    if len(entries) != len(embeddings):
        raise ValueError("Knowledge base chunks and embeddings have different lengths; rebuild it.")
    return entries, embeddings


def knowledge_base_exists(config):
    return os.path.exists(config.KNOWLEDGE_BASE_CHUNKS) and os.path.exists(config.KNOWLEDGE_BASE_EMBEDDINGS)


def top_k_entries(query, entries, embeddings, model, k):
    """The k entries whose embedding is closest (cosine) to the query; with scores."""
    query_vec = np.asarray(model.encode([query]))[0]
    matrix = np.asarray(embeddings)
    sims = matrix @ query_vec / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vec) + 1e-12)
    order = np.argsort(-sims)[:k]
    return [(entries[i], float(sims[i])) for i in order]


def entry_line(entry):
    return f"{entry['name']}: {entry['text']}" if entry.get("name") else entry["text"]


# =============================================================================
# LLM REPLIES
# =============================================================================

CHATTER = ("here are", "here is", "based on", "note:", "these permissions", "generated permissions",
           "permissions:", "i hope", "let me know")


def clean_llm_response(content):
    """Model reply -> list of permissions, one per line, without list markers or chatter."""
    content = re.sub(r"<think>.*?</think>\s*", "", content, flags=re.DOTALL)
    permissions = []
    for line in content.splitlines():
        line = re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", line).strip().strip("*").strip()
        if not line or any(line.lower().startswith(c) for c in CHATTER):
            continue
        if line not in permissions:
            permissions.append(line)
    return permissions
