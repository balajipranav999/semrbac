"""
================================================================================
pipeline_generation.py  -  RBAC Role Permission Generator: role-permission assignment (reads no ground truth)

GenerationPipeline, for the roles in ROLES_FILE:
  1. Draft        the language model writes permissions for every role
                  (drafts/<role>.txt, plus the prompt in drafts/<role>.prompt.txt)
  2. De-duplicate drafts of all roles are pooled; drafts with Sentence-BERT
                  cosine >= DEDUPLICATION_THRESHOLD form a group and the shortest
                  wording is kept -> canonical_permission_namespace.csv
  3. Standardise  every draft is replaced by its closest namespace entry, so the
                  same permission has one wording in every role
                  -> final_role_permission_map.json

It writes only to OUTPUT_DIR. The settings used are saved to
generation_settings.json.
================================================================================
"""

import glob
import os

import numpy as np
import pandas as pd
from sentence_transformers import util

from utils_data import safe_filename, save_json


class GenerationPipeline:

    def __init__(self, config, sbert_model, generator, roles, log=print):
        """roles: {role name: description}"""
        self.config = config
        self.sbert_model = sbert_model
        self.generator = generator
        self.roles = roles
        self.log = log

    def run(self, progress=None):
        """-> {role: [standardised permissions]}. progress(i, n, role) is called per role."""
        self.config.ensure_output_dirs()
        drafts = self.generate_drafts(progress)
        if not any(drafts.values()):
            self.log("!! No permissions were generated. Is the model running?")
            return {}
        namespace = self.build_namespace(drafts)
        role_map = self.standardise(drafts, namespace)
        save_json(self.config.FINAL_ROLE_PERMISSION_MAP_FILE, role_map)
        save_json(self.config.GENERATION_SETTINGS_FILE, self.config.generation_settings())
        self.log(f"Saved the role map for {len(role_map)} roles to {self.config.FINAL_ROLE_PERMISSION_MAP_FILE}")
        return role_map

    def selected_roles(self):
        items = list(self.roles.items())
        return items[:self.config.NUM_ROLES] if self.config.NUM_ROLES else items

    # 1. -----------------------------------------------------------------------
    def generate_drafts(self, progress=None):
        resume = getattr(self.config, "RESUME_DRAFTS", False)
        if not resume:
            for old in glob.glob(os.path.join(self.config.DRAFT_PERMISSIONS_DIR, "*.txt")):
                os.remove(old)                          # drafts of an earlier run must not leak in
        selected = self.selected_roles()
        self.log(f"--- Step 1: drafting permissions for {len(selected)} roles ---")
        drafts = {}
        for i, (role, description) in enumerate(selected, 1):
            if progress:
                progress(i, len(selected), role)
            base = os.path.join(self.config.DRAFT_PERMISSIONS_DIR, safe_filename(role))
            # the prompt is built for every role, also a resumed one, so the random example draws stay in step
            prompt = self.generator.build_prompt(role, description)
            saved = self._saved_draft(base, prompt) if resume else None
            if saved is not None:
                drafts[role] = saved
                self.log(f"  [{i}/{len(selected)}] {role}: {len(saved)} permissions (saved draft)")
                continue
            permissions = self.generator.answer(role, prompt)
            drafts[role] = permissions
            self.log(f"  [{i}/{len(selected)}] {role}: {len(permissions)} permissions")
            with open(base + ".txt", "w", encoding="utf-8") as f:
                f.write("\n".join(permissions) + "\n")
            with open(base + ".prompt.txt", "w", encoding="utf-8") as f:
                f.write(prompt)
        return drafts

    def _saved_draft(self, base, prompt):
        """RESUME_DRAFTS: the draft of an interrupted run, if it was written for the same prompt (any prompt
        with unseeded examples, which differ on every run) and is not empty; else None."""
        if not (os.path.exists(base + ".txt") and os.path.exists(base + ".prompt.txt")):
            return None
        with open(base + ".prompt.txt", encoding="utf-8") as f:
            same = f.read() == prompt or getattr(self.config, "FEW_SHOT_SELECTION", "") == "random-unseeded"
        with open(base + ".txt", encoding="utf-8") as f:
            permissions = [line for line in f.read().splitlines() if line.strip()]
        return permissions if same and permissions else None

    # 2. -----------------------------------------------------------------------
    def build_namespace(self, drafts):
        unique = sorted({p for perms in drafts.values() for p in perms})
        self.log(f"--- Step 2: de-duplicating {len(unique)} distinct drafts ---")
        embeddings = self.sbert_model.encode(unique, convert_to_tensor=True, show_progress_bar=False)
        clusters = util.community_detection(embeddings, min_community_size=2,
                                            threshold=self.config.DEDUPLICATION_THRESHOLD)
        clustered = {i for cluster in clusters for i in cluster}
        namespace = [min((unique[i] for i in cluster), key=len) for cluster in clusters]
        namespace += [p for i, p in enumerate(unique) if i not in clustered]
        pd.DataFrame(namespace, columns=["Permission Description"]).to_csv(
            self.config.CANONICAL_NAMESPACE_FILE, index=False)
        self.log(f"  -> Namespace: {len(namespace)} permissions ({len(clusters)} groups merged)")
        return namespace

    # 3. -----------------------------------------------------------------------
    def standardise(self, drafts, namespace):
        self.log("--- Step 3: standardising every role against the namespace ---")
        ns_embeddings = np.asarray(self.sbert_model.encode(namespace, show_progress_bar=False))
        ns_norm = ns_embeddings / (np.linalg.norm(ns_embeddings, axis=1, keepdims=True) + 1e-12)
        role_map = {}
        for role, permissions in drafts.items():
            if not permissions:
                role_map[role] = []
                continue
            vecs = np.asarray(self.sbert_model.encode(permissions, show_progress_bar=False))
            vecs = vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12)
            best = np.argmax(vecs @ ns_norm.T, axis=1)
            role_map[role] = sorted({namespace[i] for i in best})
        return role_map
