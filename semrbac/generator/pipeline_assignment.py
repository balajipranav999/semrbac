"""
================================================================================
pipeline_assignment.py  -  UA generator: user-role assignment (UA) for the generated roles

Brings the UA part of the rbac-project prototype (BERT role similarity, role
clusters, a UA matrix, an LLM variant and the comparison with the Azure
user-role assignment data) into the generator.

AssignmentPipeline, for a role map {role: [permissions]}:
  1. Similarity  every permission is embedded with Sentence-BERT; the similarity
                 of two roles is the mean cosine similarity over all pairs of
                 their permissions -> role_similarity.csv
  2. Groups      roles are grouped by that similarity: Affinity Propagation
                 (UA_NUM_CLUSTERS = 0, as in the prototype) or average-linkage
                 clustering into UA_NUM_CLUSTERS groups -> role_clusters.csv
  3. Assign      NUM_USERS synthetic users get MIN_ROLES_PER_USER to
                 MAX_ROLES_PER_USER roles each (UA_METHOD):
                   cluster  random draw guided by the groups; UA_CLUSTER_MODE
                            "spread": a user's roles come from different groups
                            first (the prototype), "cohesive": from one group first
                   llm      the language model assigns the roles, UA_LLM_BATCH_SIZE
                            users per prompt; unknown role names are dropped and
                            the limits are enforced
                   random   uniform draw, ignoring the groups (baseline)
                 With UA_COVER_ALL_ROLES every role then goes to at least one
                 user, if the limits allow it.
                 -> user_assignment.csv (UserPrincipalName, DirectoryRoles: the
                    format of data/azure/Azure_User_Assignment.csv), ua_matrix.csv
  4. UPA         UA x PA -> user_permission_assignment.csv, and the role map as
                 permission_assignment.csv (role, permission(action), description),
                 so the miner can run on the synthetic users.

compare_with_reference() compares the result with the Azure user-role
assignment data (UA_REFERENCE_FILE) by distributions (roles per user, users
per role, roles held together); synthetic and real users are not paired, so
nothing is compared user by user.

Changes from the prototype: the role similarity is computed exactly but
without the pair-by-pair loop (mean pairwise cosine = dot product of the mean
unit vectors); Affinity Propagation gets the similarity (the prototype passed
1 - similarity, which it reads as a similarity); the group order is shuffled per
user (the prototype always started with the first group); a fixed number of
groups is honoured.
================================================================================
"""

import copy
import glob
import itertools
import os
import re
import warnings
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from utils_data import save_json


# =============================================================================
# 1. ROLE SIMILARITY
# =============================================================================

def role_similarity(role_map, sbert_model):
    """-> DataFrame role x role: mean cosine similarity over all pairs of the two roles' permissions."""
    roles = list(role_map)
    perms = sorted({p for ps in role_map.values() for p in ps})
    if not perms:
        return pd.DataFrame(np.zeros((len(roles), len(roles))), index=roles, columns=roles)
    emb = np.asarray(sbert_model.encode(perms, show_progress_bar=False), dtype=float)
    emb /= np.linalg.norm(emb, axis=1, keepdims=True) + 1e-12
    index = {p: i for i, p in enumerate(perms)}
    centroids = np.zeros((len(roles), emb.shape[1]))
    for k, role in enumerate(roles):
        rows = [index[p] for p in dict.fromkeys(role_map[role])]
        if rows:
            centroids[k] = emb[rows].mean(axis=0)
    sim = np.clip(centroids @ centroids.T, -1.0, 1.0)
    return pd.DataFrame(sim, index=roles, columns=roles)


# =============================================================================
# 2. ROLE GROUPS
# =============================================================================

def cluster_roles(similarity, num_clusters=0, seed=42):
    """-> {role: group number}. num_clusters 0: Affinity Propagation decides the number."""
    roles = list(similarity.index)
    n = len(roles)
    s = similarity.to_numpy(dtype=float)
    k = min(int(num_clusters or 0), n)
    if n < 2 or k == 1:
        labels = np.zeros(n, dtype=int)
    elif k == n:
        labels = np.arange(n)
    elif k > 1:
        from sklearn.cluster import AgglomerativeClustering
        distance = np.clip(1.0 - (s + s.T) / 2, 0.0, None)
        np.fill_diagonal(distance, 0.0)
        labels = AgglomerativeClustering(n_clusters=k, metric="precomputed", linkage="average").fit_predict(distance)
    else:
        from sklearn.cluster import AffinityPropagation
        from sklearn.exceptions import ConvergenceWarning
        off_diagonal = s[~np.eye(n, dtype=bool)]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            warnings.filterwarnings("ignore", "All samples have mutually equal similarities")   # tiny role maps
            labels = AffinityPropagation(affinity="precomputed", preference=float(np.median(off_diagonal)),
                                         random_state=seed, max_iter=1000).fit_predict(s)
        if labels.min() < 0:                       # did not converge: every role its own group
            labels = np.arange(n)
    renumber = {}
    for label in labels:                           # groups numbered in order of first appearance
        renumber.setdefault(int(label), len(renumber))
    return {role: renumber[int(label)] for role, label in zip(roles, labels)}


# =============================================================================
# 3. ASSIGNMENT
# =============================================================================

def _shuffled(items, rng):
    items = list(items)
    return [items[i] for i in rng.permutation(len(items))]


def _number_of_roles(rng, min_roles, max_roles, n_roles):
    high = min(int(max_roles), n_roles)
    low = min(int(min_roles), high)
    return int(rng.integers(low, high + 1))


def assign_by_clusters(roles, clusters, users, min_roles, max_roles, mode, rng):
    """-> {user: [roles]}. Each user draws between min_roles and max_roles roles, guided by the groups."""
    groups = defaultdict(list)
    for role in roles:
        groups[clusters[role]].append(role)
    assignments = {}
    for user in users:
        k = _number_of_roles(rng, min_roles, max_roles, len(roles))
        if k == 0:
            assignments[user] = []
            continue
        if mode == "cohesive":
            first = roles[int(rng.integers(len(roles)))]
            same = _shuffled([r for r in groups[clusters[first]] if r != first], rng)
            other = _shuffled([r for r in roles if clusters[r] != clusters[first]], rng)
            chosen = ([first] + same + other)[:k]
        else:                                       # "spread": one role per group, groups in random order
            chosen = [_shuffled(groups[g], rng)[0] for g in _shuffled(groups, rng)][:k]
            chosen += _shuffled([r for r in roles if r not in chosen], rng)[:k - len(chosen)]
        assignments[user] = chosen
    return assignments


def cover_all_roles(assignments, roles, max_roles, rng):
    """Gives every role nobody holds to a user with room (or swaps out a role that others also hold).
    Changes assignments in place. -> roles that are still unassigned."""
    holders = Counter(r for rs in assignments.values() for r in rs)
    uncovered = []
    for role in roles:
        if holders[role]:
            continue
        room = [u for u, rs in assignments.items() if len(rs) < max_roles]
        if room:
            assignments[room[int(rng.integers(len(room)))]].append(role)
            holders[role] += 1
            continue
        donors = [(u, r) for u, rs in assignments.items() for r in rs if holders[r] > 1]
        if donors:
            user, old = donors[int(rng.integers(len(donors)))]
            assignments[user][assignments[user].index(old)] = role
            holders[old] -= 1
            holders[role] += 1
            continue
        uncovered.append(role)
    return uncovered


# --- language model ------------------------------------------------------------

def build_ua_prompt(role_map, users, min_roles, max_roles, permissions_shown=10, platform="", names_only=False):
    """The prompt of the prototype's LLM assignment, with its four rules. permissions_shown = 0: all."""
    intro = "You are an access-control expert who assigns roles to the users of an organisation."
    if platform:
        intro += f" The roles are for {platform}."
    blocks = []
    for name, perms in role_map.items():
        if names_only:
            blocks.append(f"Role: {name}")
            continue
        shown = perms[:permissions_shown] if permissions_shown else perms
        blocks.append(f"Role: {name}\nPermissions: " + "; ".join(shown))
    limit = (f"Every user gets at least {min_roles} and at most {max_roles} roles." if min_roles
             else f"Every user gets at most {max_roles} roles.")
    rules = [limit,
             "Use every role at least once.",
             "Use only the role names listed above, written exactly as given.",
             'Answer with the list only, one user per line: "<user>: <role name>, <role name>".']
    return "\n\n".join([
        intro,
        "Task: assign roles to the users below, given the roles and their permissions.",
        "--- ROLES ---\n" + "\n\n".join(blocks) + "\n--- END OF ROLES ---",
        "Users: " + ", ".join(users),
        "Rules:\n" + "\n".join(f"- {r}" for r in rules),
        f"Example of the format:\n{users[0]}: <role name>, <role name>",
    ])


def fit_ua_prompt(role_map, users, min_roles, max_roles, permissions_shown, platform, context_tokens,
                  answer_tokens=None):
    """build_ua_prompt with as many permissions per role (at most permissions_shown) as fit in the context,
    leaving room for the answer. About 4 characters per token. -> (prompt, permissions shown; -1 = names only)."""
    answer_tokens = answer_tokens or 40 * len(users) + 200
    budget = 4 * max(context_tokens - answer_tokens, 0)
    most = permissions_shown or max((len(p) for p in role_map.values()), default=0)
    for k in range(most, 0, -1):
        prompt = build_ua_prompt(role_map, users, min_roles, max_roles, k, platform)
        if len(prompt) <= budget:
            return prompt, k
    return build_ua_prompt(role_map, users, min_roles, max_roles, 1, platform, names_only=True), -1


def parse_llm_assignments(text, users, roles):
    """Model reply -> ({user: [roles]}, number of role names that are not in the role map)."""
    known_users = {u.lower(): u for u in users}
    known_roles = {r.lower(): r for r in roles}
    text = re.sub(r"<think>.*?</think>\s*", "", text or "", flags=re.DOTALL)
    assignments, unknown = {}, 0
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", line).replace("**", "").replace("`", "").strip()
        if ":" not in line:
            continue
        user, cell = line.split(":", 1)
        user = known_users.get(user.strip().lower())
        if not user:
            continue
        held = assignments.setdefault(user, [])
        for name in cell.split(","):
            name = name.strip().strip(".;\"'").strip()
            if not name or name.lower() in ("none", "-"):
                continue
            role = known_roles.get(name.lower())
            if role is None:
                unknown += 1
            elif role not in held:
                held.append(role)
    return assignments, unknown


def enforce_limits(assignments, users, roles, min_roles, max_roles, rng):
    """Makes every user hold min_roles to max_roles roles. Changes assignments in place. -> counts of fixes."""
    fixes = {"users_missing": 0, "users_over_max": 0, "users_topped_up": 0}
    for user in users:
        held = assignments.get(user)
        if held is None:
            fixes["users_missing"] += 1
            held = []
        if len(held) > max_roles:
            fixes["users_over_max"] += 1
            held = held[:max_roles]
        if len(held) < min(min_roles, len(roles)):
            fixes["users_topped_up"] += 1
            held = held + _shuffled([r for r in roles if r not in held], rng)[:min_roles - len(held)]
        assignments[user] = held
    return fixes


# =============================================================================
# 4. MATRICES AND NUMBERS
# =============================================================================

def ua_matrix(assignments, roles):
    """-> DataFrame user x role, 1 = the user holds the role."""
    matrix = pd.DataFrame(0, index=pd.Index(list(assignments), name="User"), columns=roles, dtype=int)
    for user, held in assignments.items():
        columns = [r for r in held if r in matrix.columns]
        if columns:
            matrix.loc[user, columns] = 1
    return matrix


def upa_matrix(ua, role_map):
    """UA x PA -> DataFrame user x permission, 1 = at least one of the user's roles grants it."""
    perms = sorted({p for ps in role_map.values() for p in ps})
    pa = pd.DataFrame(0, index=list(ua.columns), columns=perms, dtype=int)
    for role in ua.columns:
        granted = list(dict.fromkeys(role_map.get(role, [])))
        if granted:
            pa.loc[role, granted] = 1
    return (ua.dot(pa) > 0).astype(int)


def ua_statistics(assignments, roles):
    sizes = np.array([len(rs) for rs in assignments.values()] or [0])
    holders = Counter(r for rs in assignments.values() for r in rs)
    return {
        "users": len(assignments),
        "roles": len(roles),
        "assignments": int(sizes.sum()),
        "avg_roles_per_user": round(float(sizes.mean()), 3),
        "min_roles_per_user": int(sizes.min()),
        "max_roles_per_user": int(sizes.max()),
        "avg_users_per_role": round(float(sizes.sum()) / max(len(roles), 1), 3),
        "users_without_roles": int((sizes == 0).sum()) if assignments else 0,
        "roles_without_users": [r for r in roles if not holders[r]],
        "users_per_role": {r: int(holders[r]) for r in roles},
    }


def _round(value, digits=4):
    return None if value is None or (isinstance(value, float) and np.isnan(value)) else round(float(value), digits)


def _histogram(values, size):
    counts = np.bincount(np.asarray(values, dtype=int), minlength=size)[:size].astype(float)
    return counts / counts.sum() if counts.sum() else counts


def _co_assigned_pairs(assignments, roles):
    keep = set(roles)
    return {pair for rs in assignments.values()
            for pair in itertools.combinations(sorted(r for r in set(rs) if r in keep), 2)}


def compare_with_reference(generated, reference, roles):
    """Generated vs real user assignments ({user: [roles]}) by their distributions. Synthetic and real users
    are not paired (User_1 is not real user 1), so nothing is compared user by user. Returns:
      roles_per_user / reference_roles_per_user   mean roles per user
      multi_role_share / reference_multi_role_share  share of users with two or more roles
      roles_per_user_distance       Jensen-Shannon distance (base 2) of the roles-per-user histograms (0 = same)
      role_popularity_spearman      Spearman correlation of users per role, over the roles found in both
      role_distribution_distance    Jensen-Shannon distance of the share of assignments per shared role
      co_assigned_pairs_jaccard     Jaccard of the sets of shared-role pairs held together by some user"""
    from scipy.spatial.distance import jensenshannon
    from scipy.stats import spearmanr

    reference_roles = {r for rs in reference.values() for r in rs}
    shared = [r for r in roles if r in reference_roles]
    result = {"generated_roles": len(roles), "shared_roles": len(shared), "reference_users": len(reference),
              "generated_users": len(generated)}
    if not shared:
        result["note"] = "No generated role appears in the reference file; check that the role names match."
        return result
    g_sizes = [len(set(rs)) for rs in generated.values()] or [0]
    r_sizes = [len(set(rs)) for rs in reference.values()] or [0]
    width = max(max(g_sizes), max(r_sizes)) + 1
    g_hold = Counter(r for rs in generated.values() for r in set(rs) if r in reference_roles)
    r_hold = Counter(r for rs in reference.values() for r in set(rs))
    g_pop = np.array([g_hold[r] for r in shared], dtype=float)
    r_pop = np.array([r_hold[r] for r in shared], dtype=float)
    rho = float(spearmanr(g_pop, r_pop)[0]) if len(shared) > 1 and g_pop.std() and r_pop.std() else None
    g_pairs, r_pairs = _co_assigned_pairs(generated, shared), _co_assigned_pairs(reference, shared)
    either = g_pairs | r_pairs
    result.update({
        "roles_per_user": _round(np.mean(g_sizes), 3),
        "reference_roles_per_user": _round(np.mean(r_sizes), 3),
        "multi_role_share": _round(np.mean(np.array(g_sizes) >= 2)),
        "reference_multi_role_share": _round(np.mean(np.array(r_sizes) >= 2)),
        "roles_per_user_distance": _round(jensenshannon(_histogram(g_sizes, width), _histogram(r_sizes, width), base=2)),
        "role_popularity_spearman": _round(rho),
        "role_distribution_distance": (_round(jensenshannon(g_pop / g_pop.sum(), r_pop / r_pop.sum(), base=2))
                                       if g_pop.sum() and r_pop.sum() else None),
        "co_assigned_pairs_jaccard": _round(len(g_pairs & r_pairs) / len(either)) if either else None,
    })
    return result


# =============================================================================
# PIPELINE
# =============================================================================

class AssignmentPipeline:

    def __init__(self, config, sbert_model, role_map, log=print, api_key=None, llm_call=None):
        """role_map: {role: [permissions]}. llm_call(prompt) -> reply replaces the configured model (tests)."""
        self.config = config
        self.sbert_model = sbert_model
        self.role_map = {str(r): list(dict.fromkeys(p)) for r, p in role_map.items()}
        self.log = log
        self.api_key = api_key
        self.llm_call = llm_call
        self.rng = np.random.default_rng(config.RANDOM_SEED)

    def run(self, reference=None, progress=None):
        """reference: {user: [roles]} from the Azure user-role assignment data, for the comparison. progress(i, n, text) per LLM batch.
        -> {"assignments", "roles", "similarity", "clusters", "stats", "repairs", "uncovered_roles", "comparison"}"""
        c = self.config
        c.validate_assignment()
        if not self.role_map:
            raise ValueError("The role map is empty; run the generation first.")
        os.makedirs(c.ASSIGNMENT_DIR, exist_ok=True)
        roles = list(self.role_map)
        users = [f"User_{i}" for i in range(1, int(c.NUM_USERS) + 1)]
        self.log(f"--- User assignment: {len(users)} users, {len(roles)} roles, method '{c.UA_METHOD}' ---")

        similarity = role_similarity(self.role_map, self.sbert_model)
        clusters = cluster_roles(similarity, c.UA_NUM_CLUSTERS, c.RANDOM_SEED)
        self.log(f"  -> {len(set(clusters.values()))} role groups")

        repairs = {}
        if c.UA_METHOD == "llm":
            assignments, repairs = self.assign_with_llm(users, roles, progress)
        elif c.UA_METHOD == "random":               # every role its own group: a uniform draw
            assignments = assign_by_clusters(roles, {r: i for i, r in enumerate(roles)}, users,
                                             c.MIN_ROLES_PER_USER, c.MAX_ROLES_PER_USER, "spread", self.rng)
        else:
            assignments = assign_by_clusters(roles, clusters, users, c.MIN_ROLES_PER_USER, c.MAX_ROLES_PER_USER,
                                             c.UA_CLUSTER_MODE, self.rng)
        if c.UA_COVER_ALL_ROLES:
            uncovered = cover_all_roles(assignments, roles, int(c.MAX_ROLES_PER_USER), self.rng)
        else:
            held = {r for rs in assignments.values() for r in rs}
            uncovered = [r for r in roles if r not in held]
        if uncovered:
            self.log(f"!! {len(uncovered)} roles have no user (more roles than users x MAX_ROLES_PER_USER?).")
        order = {r: i for i, r in enumerate(roles)}
        assignments = {u: sorted(rs, key=order.get) for u, rs in assignments.items()}

        stats = ua_statistics(assignments, roles)
        comparison = compare_with_reference(assignments, reference, roles) if reference else None
        result = {"assignments": assignments, "roles": roles, "similarity": similarity, "clusters": clusters,
                  "stats": stats, "repairs": repairs, "uncovered_roles": uncovered, "comparison": comparison}
        self.save(result)
        self.log(f"  -> {stats['assignments']} assignments, {stats['avg_roles_per_user']} roles per user; "
                 f"saved to {c.ASSIGNMENT_DIR}")
        return result

    # -------------------------------------------------------------------------

    def assign_with_llm(self, users, roles, progress=None):
        c = self.config
        call = self.llm_call or self._model_call()
        folder = os.path.join(c.ASSIGNMENT_DIR, "llm")
        os.makedirs(folder, exist_ok=True)
        for old in glob.glob(os.path.join(folder, "*.txt")):
            os.remove(old)                          # answers of an earlier run must not leak in
        size = int(c.UA_LLM_BATCH_SIZE)
        batches = [users[i:i + size] for i in range(0, len(users), size)]
        assignments, unknown = {}, 0
        for b, batch in enumerate(batches, 1):
            if progress:
                progress(b, len(batches), f"{batch[0]} to {batch[-1]}")
            prompt, shown = fit_ua_prompt(self.role_map, batch, int(c.MIN_ROLES_PER_USER), int(c.MAX_ROLES_PER_USER),
                                          int(c.UA_PROMPT_PERMISSIONS), c.PLATFORM_NAME.strip(), int(c.LLM_CONTEXT))
            if b == 1 and shown != int(c.UA_PROMPT_PERMISSIONS) and shown < max(map(len, self.role_map.values())):
                self.log(f"  -> {len(self.role_map)} roles: " + ("only the role names fit" if shown < 0 else
                         f"{shown} permissions per role fit") + f" in the model's context ({c.LLM_CONTEXT} tokens)")
            answer = call(prompt) or ""
            for suffix, text in (("prompt", prompt), ("answer", answer)):
                with open(os.path.join(folder, f"batch_{b}.{suffix}.txt"), "w", encoding="utf-8") as f:
                    f.write(text)
            parsed, bad = parse_llm_assignments(answer, batch, roles)
            if not parsed:
                self.log(f"!! Batch {b}: no usable answer from the model; its users get random roles.")
            assignments.update(parsed)
            unknown += bad
        repairs = {"unknown_role_names": unknown,
                   **enforce_limits(assignments, users, roles, int(c.MIN_ROLES_PER_USER),
                                    int(c.MAX_ROLES_PER_USER), self.rng)}
        if any(repairs.values()):
            self.log(f"  -> fixed in the model's answer: {repairs}")
        return assignments, repairs

    def _model_call(self):
        from llm_generator import LLMGenerator
        cfg = copy.copy(self.config)
        cfg.GENERATION_STRATEGY = "zero-shot"       # the generator is used only to call the model
        generator = LLMGenerator(cfg, log=self.log, api_key=self.api_key)
        generator.connect()
        return generator._call

    def save(self, result):
        c = self.config
        assignments, roles = result["assignments"], result["roles"]
        pd.DataFrame({"UserPrincipalName": list(assignments),
                      "DirectoryRoles": [", ".join(rs) for rs in assignments.values()]}).to_csv(
            c.USER_ASSIGNMENT_FILE, index=False)
        ua = ua_matrix(assignments, roles)
        ua.to_csv(c.UA_MATRIX_FILE)
        upa_matrix(ua, self.role_map).to_csv(c.UPA_FILE)
        pd.DataFrame([(r, p, p) for r in roles for p in self.role_map[r]],
                     columns=["role", "permission(action)", "description"]).to_csv(
            c.PERMISSION_ASSIGNMENT_FILE, index=False)
        result["similarity"].round(4).to_csv(c.ROLE_SIMILARITY_FILE)
        pd.DataFrame(list(result["clusters"].items()), columns=["role", "group"]).to_csv(
            c.ROLE_CLUSTERS_FILE, index=False)
        save_json(c.ASSIGNMENT_SUMMARY_FILE, {
            "settings": c.assignment_settings(), "stats": result["stats"], "repairs": result["repairs"],
            "uncovered_roles": result["uncovered_roles"], "comparison": result["comparison"]})
