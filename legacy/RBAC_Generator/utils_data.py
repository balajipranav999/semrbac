"""
================================================================================
utils_data.py

Contains helper functions for loading data, processing text, and RAG retrieval.
These are shared utilities used by the different pipelines.
================================================================================
"""

import os
import re
import json
import pandas as pd
import torch
from sentence_transformers import SentenceTransformer, util


def load_ground_truth_roles(desc_filepath, perm_filepath):
    """
    Loads and merges the two CSV files to create a structured dictionary of roles.

    Returns:
        A dictionary in the format:
        {
            "Role Name": {
                "description": "Role description...",
                "permissions": ["Permission 1", "Permission 2", ...]
            },
            ...
        }
    """
    if not os.path.exists(desc_filepath) or not os.path.exists(perm_filepath):
        print(f"Error: One or both ground truth files not found.")
        print(f"Checked for '{desc_filepath}' and '{perm_filepath}'")
        return None
    try:
        desc_df = pd.read_csv(desc_filepath)
        perm_df = pd.read_csv(perm_filepath)

        # Clean column names
        desc_df.columns = ['Role Name', 'Description'] + desc_df.columns[2:].tolist()
        perm_df.columns = ['Role Name', 'Permission ID', 'Permission Description']

        perm_df.dropna(subset=['Permission Description'], inplace=True)

        # Group permissions by Role Name
        permissions_grouped = perm_df.groupby('Role Name')['Permission Description'].apply(list).reset_index()

        # Merge descriptions and permissions
        merged_df = pd.merge(desc_df[['Role Name', 'Description']], permissions_grouped, on='Role Name', how='inner')

        roles = {}
        for _, row in merged_df.iterrows():
            roles[row['Role Name']] = {
                "description": row['Description'],
                "permissions": row['Permission Description']
            }

        print(f"Loaded {len(roles)} ground truth roles.")
        return roles
    except Exception as e:
        print(f"An unexpected error occurred while loading ground truth data: {e}")
        return None


def load_generated_roles(filepath):
    """
    Loads the generated role-permission map from a JSON file.

    Returns:
        A dictionary in the format:
        {
            "Role Name": ["Permission 1", "Permission 2", ...],
            ...
        }
    """
    if not os.path.exists(filepath):
        print(f"Error: Generated PA file not found at '{filepath}'.");
        return None
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            generated_roles = json.load(f)
        print(f"Loaded {len(generated_roles)} generated roles from '{filepath}'.")
        return generated_roles
    except Exception as e:
        print(f"An unexpected error occurred while loading generated data: {e}");
        return None


def find_relevant_context(query, chunks, chunk_embeddings, model, top_k=5):
    """
    Finds the top_k most relevant chunks from the knowledge base using
    semantic search.
    """
    query_embedding = model.encode(query, convert_to_tensor=True)
    cos_scores = util.pytorch_cos_sim(query_embedding, chunk_embeddings)[0]

    # Get top_k results
    top_results = torch.topk(cos_scores, k=min(top_k, len(chunks)))

    return [chunks[i] for i in top_results.indices]


def clean_llm_response(content):
    """
    Cleans the raw LLM string output into a clean list of permissions.
    """
    # Remove potential "think" blocks from LLMs that use them
    content = re.sub(r"<think>.*?</think>\n?", "", content, flags=re.DOTALL).strip()

    predicted_permissions = []
    for line in content.split('\n'):
        # Strip whitespace, then remove list markers ('-', '*', '1.', etc.)
        cleaned_line = line.strip().lstrip('-* ').lstrip('123456789. ').strip()

        # Filter out empty lines or common LLM chatter
        if cleaned_line and not any(phrase in cleaned_line for phrase in [
            "Generated Permissions:", "Here", "Based", "Note:", "These permissions"
        ]):
            predicted_permissions.append(cleaned_line)

    return predicted_permissions