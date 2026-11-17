"""
================================================================================
llm_generator.py

Contains the LLMGenerator class, which is responsible for building prompts
and interfacing with the Ollama model to generate permissions based on
the selected strategy.
================================================================================
"""

import ollama
import numpy as np
import os
from openai import OpenAI
from utils_data import find_relevant_context, clean_llm_response
from google import genai


class LLMGenerator:
    """
    Handles all LLM prompting and permission generation logic.
    """

    def __init__(self, config, sbert_model=None, all_roles_data=None,
                 kb_chunks=None, kb_embeddings=None):
        """
        Initializes the generator with necessary data and models.
        """
        self.config = config
        self.sbert_model = sbert_model
        self.all_roles_data = all_roles_data
        self.kb_chunks = kb_chunks
        self.kb_embeddings = kb_embeddings
        # --- NEW: Service Detection ---
        self.llm_service = "ollama"  # Default
        self.openai_client = None
        self.gemini_client = None

        if "gpt" in self.config.LLM_MODEL_NAME.lower():
            self.llm_service = "openai"
            # Check for the API key in the environment
            if "OPENAI_API_KEY" not in os.environ:
                print("FATAL ERROR: OpenAI model selected, but OPENAI_API_KEY environment variable is not set.")
                # This error will be caught by main.py or app.py
                raise ValueError("OPENAI_API_KEY not set.")

            self.openai_client = OpenAI()
            print("LLMGenerator initialized for OpenAI.")
        elif "gemini" in self.config.LLM_MODEL_NAME.lower():
            self.llm_service = "gemini"
            # Check for the API key in the environment
            if "GEMINI_API_KEY" not in os.environ:
                print("FATAL ERROR: Gemini model selected, but GEMINI_API_KEY environment variable is not set.")
                # This error will be caught by main.py or app.py
                raise ValueError("GEMINI_API_KEY not set.")

            self.gemini_client = genai.Client()
            print("LLMGenerator initialized for Gemini.")
        else:
            print(f"LLMGenerator initialized for Ollama (Model: {self.config.LLM_MODEL_NAME}).")

    def generate_permissions(self, role_name, role_description, ground_truth_count):
        """
        Generates permissions for a role using the strategy defined in config.
        """
        strategy = self.config.GENERATION_STRATEGY
        print(f"--- Generating permissions for: {role_name} (Strategy: {strategy}) ---")
        prompt = ""

        try:
            if strategy == 'few-shot':
                prompt = self._build_few_shot_prompt(role_name, role_description, ground_truth_count)
            elif strategy == 'rag':
                prompt = self._build_rag_prompt(role_name, role_description, ground_truth_count)
            elif strategy == 'rag-few-shot':
                prompt = self._build_rag_few_shot_prompt(role_name, role_description, ground_truth_count)
            else:
                print(f"  -> ERROR: Unknown generation strategy '{strategy}'.")
                return []
        except ValueError as e:
            print(f"  -> ERROR building prompt: {e}")
            return []

        # --- LLM Call Routing ---
        if self.llm_service == "openai":
            return self._call_openai(prompt)
        elif self.llm_service == "gemini":
            return self._call_gemini(prompt)
        else:
            return self._call_ollama(prompt)

    def _call_ollama(self, prompt):
        """Helper to call the Ollama API."""
        try:
            response = ollama.chat(
                model=self.config.LLM_MODEL_NAME,
                options={'temperature': 0.1},
                messages=[{'role': 'user', 'content': prompt}]
            )
            content = response['message']['content']
            predicted_permissions = clean_llm_response(content)
            print(f"  -> Generated {len(predicted_permissions)} predicted permissions (Ollama).")
            return predicted_permissions
        except Exception as e:
            print(f"  -> Error communicating with Ollama: {e}")
            return []

    def _call_openai(self, prompt):
        """Helper to call the OpenAI API."""
        try:
            response = self.openai_client.chat.completions.create(
                model=self.config.LLM_MODEL_NAME,
                messages=[{'role': 'user', 'content': prompt}]
            )
            content = response.choices[0].message.content
            predicted_permissions = clean_llm_response(content)
            print(f"  -> Generated {len(predicted_permissions)} predicted permissions (OpenAI).")
            return predicted_permissions
        except Exception as e:
            print(f"  -> Error communicating with OpenAI: {e}")
            return []

    def _call_gemini(self, prompt):
        """Helper to call the Gemini API."""
        try:
            # Maps the prompt to the 'contents' parameter expected by Gemini
            response = self.gemini_client.models.generate_content(
                model=self.config.LLM_MODEL_NAME,
                contents=[{'role': 'user', 'parts': [{'text': prompt}]}]
            )

            # Accessing the text directly (standard in Gemini SDKs)
            content = response.text
            print(content)

            predicted_permissions = clean_llm_response(content)
            print(f"  -> Generated {len(predicted_permissions)} predicted permissions (Gemini).")
            return predicted_permissions

        except Exception as e:
            print(f"  -> Error communicating with Gemini: {e}")
            return []

    def _get_few_shot_examples(self, current_role_name, num_examples=3, num_perms=3):
        """Helper to get random examples for few-shot prompts."""
        if not self.all_roles_data:
            raise ValueError("Few-shot strategy requires 'all_roles_data'.")

        other_role_names = [name for name in self.all_roles_data if name != current_role_name]
        if len(other_role_names) < num_examples:
            print(f"  -> Warning: Not enough other roles for {num_examples} examples. Using {len(other_role_names)}.")
            num_examples = len(other_role_names)

        example_names = np.random.choice(other_role_names, size=num_examples, replace=False)
        example_string = ""
        for name in example_names:
            example_string += f"\nEXAMPLE ROLE:\n"
            example_string += f"Role Description: \"{self.all_roles_data[name]['description']}\"\n"
            example_string += f"Generated Permissions:\n"
            for perm in self.all_roles_data[name]['permissions'][:num_perms]:
                example_string += f"- {perm}\n"
        return example_string

    def _get_rag_context(self, role_description, top_k=3):
        """Helper to get RAG context."""
        if not self.kb_chunks or self.kb_embeddings is None or self.sbert_model is None:
            raise ValueError("RAG strategy requires knowledge base, embeddings, and SBERT model.")

        context = find_relevant_context(role_description, self.kb_chunks, self.kb_embeddings, self.sbert_model,
                                        top_k=top_k)
        return "\n\n".join([f"- {c}" for c in context])

    def _build_few_shot_prompt(self, role_name, role_description, ground_truth_count):
        """Builds the prompt for the 'few-shot' strategy."""
        example_string = self._get_few_shot_examples(role_name, num_examples=3, num_perms=3)
        return f"""
You are an expert in cloud security and Microsoft Azure. Your task is to generate a list of human-readable permission descriptions based on a role's official description.
You MUST strictly adhere to the style, tone, and level of detail of the examples. Do NOT invent new capabilities.

--- EXAMPLES ---
{example_string}
--- END OF EXAMPLES ---

Now, perform the real task. Based ONLY on the following official role description for "{role_name}", generate a list of exactly {ground_truth_count} human-readable permission descriptions.

Role Description: "{role_description}"
Your entire response must consist ONLY of the list of permissions, with each on a new line, prefixed with a dash (-).
"""

    def _build_rag_prompt(self, role_name, role_description, ground_truth_count):
        """Builds the prompt for the 'rag' strategy."""
        context_string = self._get_rag_context(role_description, top_k=5)
        return f"""
You are an expert Azure security architect. Your task is to generate a list of human-readable permission descriptions for a role.
You MUST use the provided context from the official documentation to inform your answer.

**Official Role Description**: "{role_description}"

**--- CONTEXT FROM DOCUMENTATION ---**
{context_string}
**--- END OF CONTEXT ---**

Based on the role description and the provided context, generate a list of exactly {ground_truth_count} human-readable permission descriptions.
IMPORTANT: Do not invent capabilities not mentioned. Your entire response must consist ONLY of the list of permissions, with each on a new line, prefixed with a dash (-).
"""

    def _build_rag_few_shot_prompt(self, role_name, role_description, ground_truth_count):
        """Builds the prompt for the 'rag-few-shot' strategy."""
        example_string = self._get_few_shot_examples(role_name, num_examples=2, num_perms=2)
        context_string = self._get_rag_context(role_description, top_k=7)
        return f"""
You are an expert Azure security architect. Your task is to generate a list of human-readable permission descriptions for a role.
You MUST follow the style and level of detail shown in the examples.
You MUST also use the provided documentation context to ensure your answer is factually grounded.

--- STYLE GUIDE (EXAMPLES) ---
{example_string}
--- END OF EXAMPLES ---

--- KNOWLEDGE BASE (CONTEXT FROM DOCUMENTATION) ---
{context_string}
--- END OF CONTEXT ---

Now, perform the real task. Based on the official role description for "{role_name}" AND the provided knowledge base context, generate a list of exactly {ground_truth_count} human-readable permission descriptions.
Your entire response must consist ONLY of the list of permissions, with each on a new line, prefixed with a dash (-).

Official Role Description: "{role_description}"
"""