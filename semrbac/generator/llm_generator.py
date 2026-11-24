"""
================================================================================
llm_generator.py  -  builds the prompt for one role and calls the language model

Strategies (config.GENERATION_STRATEGY):
  zero-shot     role name and description only
  few-shot      + a few example roles from EXAMPLES_FILE (never the role itself)
  rag           + the knowledge-base permissions closest to the role description
  rag-few-shot  + both

The number of permissions comes from PERMISSION_COUNT_MODE: auto, fixed, range,
or per-role (a number for each role, passed in as `counts`).

Back-ends (config.LLM_PROVIDER): Ollama, OpenAI (OPENAI_API_KEY) and Gemini
(GEMINI_API_KEY). With "auto", a model name containing "gpt" uses OpenAI, one
containing "gemini" uses Gemini, and any other name Ollama. An API key can also
be passed directly (the web UI does this), so it never goes into the environment.
================================================================================
"""

import os

import numpy as np

from config import PROVIDERS
from utils_data import clean_llm_response, top_k_entries


def provider_of(config):
    if config.LLM_PROVIDER != "auto":
        return config.LLM_PROVIDER
    name = config.LLM_MODEL_NAME.lower()
    return "openai" if "gpt" in name else "gemini" if "gemini" in name else "ollama"


class LLMGenerator:

    def __init__(self, config, sbert_model=None, examples=None, role_descriptions=None,
                 kb_entries=None, kb_embeddings=None, log=print, api_key=None, counts=None):
        """
        examples          {role: [permission description]} for few-shot prompts
        role_descriptions {role: description}, used to describe the example roles
        kb_entries        knowledge-base entries and their embeddings, for RAG
        counts            {role: number of permissions}, for PERMISSION_COUNT_MODE "per-role"
        """
        self.config = config
        self.counts = counts or {}
        self.sbert_model = sbert_model
        self.examples = examples or {}
        self.role_descriptions = role_descriptions or {}
        self.kb_entries = kb_entries
        self.kb_embeddings = kb_embeddings
        self.log = log
        self.rng = np.random.default_rng(config.RANDOM_SEED)

        if config.uses_examples and not self.examples:
            raise ValueError(f"The '{config.GENERATION_STRATEGY}' strategy needs example roles (EXAMPLES_FILE).")
        if config.uses_knowledge_base and (kb_entries is None or kb_embeddings is None or sbert_model is None):
            raise ValueError(f"The '{config.GENERATION_STRATEGY}' strategy needs the knowledge base.")

        self.service = provider_of(config)
        self.api_key = api_key
        self.client = None

    def connect(self):
        """Creates the client of the chosen back-end; fails early if an API key is missing."""
        if self.client is not None:
            return
        env_var = PROVIDERS[self.service][1]
        key = self.api_key or (os.environ.get(env_var) if env_var else None)
        if env_var and not key:
            raise ValueError(f"{self.service} model selected, but no API key was given ({env_var}).")
        if self.service == "openai":
            from openai import OpenAI
            self.client = OpenAI(api_key=key)
        elif self.service == "gemini":
            from google import genai
            self.client = genai.Client(api_key=key)
        else:
            import ollama
            self.client = ollama
        self.log(f"LLM: {self.config.LLM_MODEL_NAME} ({self.service}), strategy: {self.config.GENERATION_STRATEGY}")

    # -------------------------------------------------------------------------

    def generate_permissions(self, role_name, role_description):
        """-> (permissions, prompt)."""
        prompt = self.build_prompt(role_name, role_description)
        permissions = clean_llm_response(self._call(prompt))
        cap = self._max_count(role_name)
        return permissions[:cap], prompt

    def build_prompt(self, role_name, role_description):
        platform = self.config.PLATFORM_NAME.strip()
        intro = "You are a cloud architect who designs role-based access control (RBAC)."
        if platform:
            intro += f" The roles are for {platform}."
        parts = [
            intro,
            f'Task: list the permissions that the role "{role_name}" needs. Write each permission as a short, '
            f"human-readable description of one thing the role holder can do.",
            f'Role description: "{role_description}"',
        ]
        if self.config.uses_examples:
            parts.append("--- EXAMPLE ROLES (follow their style and level of detail; do not copy them) ---\n"
                         + self._examples_text(role_name) + "\n--- END OF EXAMPLES ---")
        if self.config.uses_knowledge_base:
            parts.append("--- PERMISSION REFERENCE (from the documentation; use it to stay factual, "
                         "and leave out entries the role does not need) ---\n"
                         + self._reference_text(role_description) + "\n--- END OF REFERENCE ---")
        grounding = "the role description and the reference" if self.config.uses_knowledge_base else "the role description"
        rules = [self._count_rule(role_name), f"Base every permission on {grounding}. Do not invent capabilities."]
        if self.config.uses_knowledge_base:
            rules.append("Write in plain words, like the reference. Do not copy API names or identifiers.")
        rules.append('Answer with the list only: one permission per line, each starting with "- ".')
        parts.append("Rules:\n" + "\n".join(f"- {r}" for r in rules))
        return "\n\n".join(parts)

    # -------------------------------------------------------------------------

    def _role_count(self, role_name):
        if self.config.PERMISSION_COUNT_MODE == "per-role":
            return self.counts.get(role_name)
        return self.config.PERMISSION_COUNT if self.config.PERMISSION_COUNT_MODE == "fixed" else None

    def _count_rule(self, role_name=None):
        c = self.config
        exact = self._role_count(role_name)
        if exact:
            return f"Write exactly {exact} permissions."
        if c.PERMISSION_COUNT_MODE == "range":
            return f"Write between {c.PERMISSION_COUNT_MIN} and {c.PERMISSION_COUNT_MAX} permissions."
        return (f"Write as many permissions as the role needs, and no more than {c.PERMISSION_COUNT_MAX}. "
                "Do not pad the list.")

    def _max_count(self, role_name=None):
        return self._role_count(role_name) or self.config.PERMISSION_COUNT_MAX

    def _examples_text(self, role_name):
        others = sorted(r for r in self.examples if r != role_name)   # leave the role itself out
        chosen = self.rng.choice(others, size=min(self.config.FEW_SHOT_ROLES, len(others)), replace=False)
        blocks = []
        for name in chosen:
            lines = [f"Role: {name}"]
            if name in self.role_descriptions:
                lines.append(f'Description: "{self.role_descriptions[name]}"')
            lines.append("Permissions:")
            lines += [f"- {p}" for p in self.examples[name][:self.config.FEW_SHOT_PERMISSIONS]]
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)

    def _reference_text(self, role_description):
        """The RAG_TOP_K closest entries, as plain descriptions (identifiers are left out)."""
        hits = top_k_entries(role_description, self.kb_entries, self.kb_embeddings, self.sbert_model,
                             self.config.RAG_TOP_K)
        return "\n".join(f"- {entry['text']}" for entry, _ in hits)

    def _call(self, prompt):
        self.connect()
        temperature = self.config.LLM_TEMPERATURE
        try:
            if self.service == "openai":
                reply = self.client.chat.completions.create(
                    model=self.config.LLM_MODEL_NAME, messages=[{"role": "user", "content": prompt}])
                return reply.choices[0].message.content or ""
            if self.service == "gemini":
                reply = self.client.models.generate_content(
                    model=self.config.LLM_MODEL_NAME, contents=[{"role": "user", "parts": [{"text": prompt}]}])
                return reply.text or ""
            reply = self.client.chat(model=self.config.LLM_MODEL_NAME,
                                     options={"temperature": temperature, "seed": self.config.RANDOM_SEED,
                                              "num_predict": self.config.LLM_MAX_TOKENS,
                                              "num_ctx": self.config.LLM_CONTEXT},
                                     messages=[{"role": "user", "content": prompt}])
            return reply["message"]["content"]
        except Exception as e:
            self.log(f"!! Error from {self.service}: {e}")
            return ""
