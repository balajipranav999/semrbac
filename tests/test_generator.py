"""Role generator: knowledge-base extraction, prompts, and the separation of
generation (no ground truth) from validation. Uses a fake language model and a
word-hashing embedder, so no model is downloaded and no LLM is called."""

import json
import os
import sys

import numpy as np
import pytest

pytest.importorskip("sentence_transformers")
torch = pytest.importorskip("torch")

GENERATOR_DIR = os.path.join(os.path.dirname(__file__), "..", "semrbac", "generator")
sys.path.insert(0, os.path.abspath(GENERATOR_DIR))

import knowledge_base_builder as kb  # noqa: E402
from config import Config  # noqa: E402
from llm_generator import LLMGenerator  # noqa: E402
from utils_data import clean_llm_response, load_role_descriptions, load_role_permissions  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "azure")


class HashEmbedder:
    """Stands in for Sentence-BERT: normalised bag of hashed words."""

    def encode(self, texts, convert_to_tensor=False, show_progress_bar=False):
        from sklearn.feature_extraction.text import HashingVectorizer
        single = isinstance(texts, str)
        vecs = HashingVectorizer(n_features=512, alternate_sign=False).transform(
            [texts] if single else list(texts)).toarray().astype(np.float32)
        vecs /= np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12
        vecs = vecs[0] if single else vecs
        return torch.from_numpy(vecs) if convert_to_tensor else vecs


def make_config(tmp_path, **overrides):
    cfg = Config()
    cfg.OUTPUT_DIR = str(tmp_path / "out")
    cfg.NUM_ROLES = 3
    cfg.KNOWLEDGE_BASE_CHUNKS = str(tmp_path / "kb.json")
    cfg.KNOWLEDGE_BASE_EMBEDDINGS = str(tmp_path / "kb.npy")
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return cfg


def write_kb(cfg, sbert):
    entries = [{"name": "User.Read.All", "text": "Read all users' full profiles."},
               {"name": "Group.ReadWrite.All", "text": "Read and write all groups."},
               {"name": "Policy.Read.All", "text": "Read your organization's policies."}]
    with open(cfg.KNOWLEDGE_BASE_CHUNKS, "w", encoding="utf-8") as f:
        json.dump(entries, f)
    np.save(cfg.KNOWLEDGE_BASE_EMBEDDINGS, sbert.encode([e["text"] for e in entries]))


# --- knowledge base -----------------------------------------------------------

def test_parse_pages():
    assert kb.parse_pages(None, 5) == [0, 1, 2, 3, 4]
    assert kb.parse_pages("2-3,5", 10) == [1, 2, 4]
    assert kb.parse_pages("4-99", 5) == [3, 4]


def test_entry_text_keeps_only_name_display_and_description():
    raw = {"name": "AccessReview.Read.All", "cells": {
        ("DisplayText", "Application"): ["Read all access reviews"],
        ("Description", "Application"): ["Allows the app to read access", "reviews, without a signed-in user."],
        ("DisplayText", "Delegated"): ["-"]}}
    assert kb._entry_text(raw) == {"name": "AccessReview.Read.All",
                                   "text": "Read all access reviews. Allows the app to read access reviews."}
    assert kb._join(["backed-", "up data"]) == "backed-up data"


def test_bundled_knowledge_base_holds_permission_entries_only():
    with open(os.path.join(DATA, "knowledge_base", "knowledge_base_chunks.json"), encoding="utf-8") as f:
        entries = json.load(f)
    assert len(entries) > 500
    assert all(kb.PERMISSION_NAME.match(e["name"]) and e["text"] for e in entries)
    assert len(entries) == len(np.load(os.path.join(DATA, "knowledge_base", "knowledge_base_embeddings.npy")))


def test_bundled_action_catalogue_is_the_default_and_names_no_roles():
    cfg = Config()
    assert os.path.basename(cfg.KB_SOURCE_FILE) == "entra_resource_actions.csv"
    with open(os.path.join(DATA, "knowledge_base", "entra_actions_chunks.json"), encoding="utf-8") as f:
        entries = json.load(f)
    assert len(entries) > 900 and all(e["name"].startswith("microsoft.") and e["text"] for e in entries)
    assert len(entries) == len(np.load(os.path.join(DATA, "knowledge_base", "entra_actions_embeddings.npy")))
    roles = load_role_descriptions(os.path.join(DATA, "Azure_Roles_Description.csv"))
    with open(os.path.join(DATA, "knowledge_base", "entra_resource_actions.csv"), encoding="utf-8") as f:
        header = f.readline().strip().split(",")
    assert header == ["action", "description", "namespace", "privileged"]   # no role column
    assert not any(e["text"] in roles for e in entries)


def test_csv_catalogue(tmp_path):
    path = tmp_path / "catalogue.csv"
    path.write_text("permission,description\ns3:GetObject,Read an object\ns3:GetObject,Read an object\n")
    assert kb.extract_entries(str(path), log=lambda *_: None) == [{"name": "s3:GetObject", "text": "Read an object"}]


# --- inputs and replies -------------------------------------------------------

def test_loaders_accept_released_csvs():
    roles = load_role_descriptions(os.path.join(DATA, "Azure_Roles_Description.csv"))
    perms = load_role_permissions(os.path.join(DATA, "Azure_Permission_Assignment.csv"))
    assert len(roles) > 100 and all(isinstance(d, str) and d for d in roles.values())
    assert len(perms) > 100 and len(set(perms) & set(roles)) > 100


def test_clean_llm_response():
    reply = "<think>x</think>Here are the permissions:\n- Read users\n2. Reset passwords\n* Read users\n"
    assert clean_llm_response(reply) == ["Read users", "Reset passwords"]


# --- prompts ------------------------------------------------------------------

@pytest.mark.parametrize("mode, expected", [("auto", "no more than 20"), ("fixed", "exactly 7"),
                                            ("range", "between 3 and 9")])
def test_count_rule_comes_from_settings(tmp_path, mode, expected):
    cfg = make_config(tmp_path, GENERATION_STRATEGY="zero-shot", PERMISSION_COUNT_MODE=mode,
                      PERMISSION_COUNT=7, PERMISSION_COUNT_MIN=3, PERMISSION_COUNT_MAX=20 if mode == "auto" else 9)
    prompt = LLMGenerator(cfg).build_prompt("Helpdesk Administrator", "Can reset passwords.")
    assert expected in prompt.lower()


def test_reference_lists_descriptions_without_identifiers(tmp_path):
    sbert = HashEmbedder()
    cfg = make_config(tmp_path, GENERATION_STRATEGY="rag", RAG_TOP_K=2)
    write_kb(cfg, sbert)
    with open(cfg.KNOWLEDGE_BASE_CHUNKS, encoding="utf-8") as f:
        entries = json.load(f)
    generator = LLMGenerator(cfg, sbert_model=sbert, kb_entries=entries,
                             kb_embeddings=np.load(cfg.KNOWLEDGE_BASE_EMBEDDINGS))
    prompt = generator.build_prompt("Groups Administrator", "Read and write all groups.")
    assert "- Read and write all groups." in prompt
    assert not any(e["name"] in prompt for e in entries)
    assert "Do not copy API names" in prompt


def test_match_f1_counts_only_close_pairs(tmp_path):
    from pipeline_validation import ValidationPipeline
    cfg = make_config(tmp_path, MATCH_THRESHOLD=0.7)
    v = ValidationPipeline(cfg, HashEmbedder(), "gen.json", "res.json", log=lambda *_: None)
    m = v.match_role(["read all users", "reset passwords", "delete the tenant"],
                     ["read all users", "reset passwords"])["metrics"]
    assert m["match_precision"] == pytest.approx(2 / 3) and m["match_recall"] == 1.0
    assert m["match_f1"] == pytest.approx(0.8)
    far = v.match_role(["manage billing"], ["read all users"])["metrics"]
    assert far["recall"] == 1.0 and far["match_f1"] == 0.0     # paired by count, but not close enough


def test_role_is_never_its_own_example(tmp_path):
    cfg = make_config(tmp_path, GENERATION_STRATEGY="few-shot", FEW_SHOT_ROLES=5)
    examples = {"A": ["secret-a"], "B": ["perm-b"], "C": ["perm-c"]}
    for seed in range(5):
        cfg.RANDOM_SEED = seed
        assert "secret-a" not in LLMGenerator(cfg, examples=examples).build_prompt("A", "desc")


def test_platform_is_configurable(tmp_path):
    cfg = make_config(tmp_path, GENERATION_STRATEGY="zero-shot", PLATFORM_NAME="AWS IAM")
    assert "AWS IAM" in LLMGenerator(cfg).build_prompt("R", "d")
    cfg.PLATFORM_NAME = ""
    assert "Azure" not in LLMGenerator(cfg).build_prompt("R", "d")


@pytest.mark.parametrize("provider, model, expected", [
    ("auto", "llama3.1:8b", "ollama"), ("auto", "gpt-4o-mini", "openai"), ("auto", "gemini-2.5-flash", "gemini"),
    ("openai", "o4-mini", "openai")])
def test_provider_choice(tmp_path, provider, model, expected):
    cfg = make_config(tmp_path, GENERATION_STRATEGY="zero-shot", LLM_PROVIDER=provider, LLM_MODEL_NAME=model)
    assert LLMGenerator(cfg).service == expected


def test_missing_api_key_fails_early(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = make_config(tmp_path, GENERATION_STRATEGY="zero-shot", LLM_PROVIDER="openai")
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        LLMGenerator(cfg).connect()


# --- a number of permissions per role ------------------------------------------

def test_per_role_counts_reach_the_prompt(tmp_path):
    cfg = make_config(tmp_path, GENERATION_STRATEGY="zero-shot", PERMISSION_COUNT_MODE="per-role",
                      PERMISSION_COUNT_MAX=15)
    generator = LLMGenerator(cfg, counts={"A": 4})
    assert "exactly 4" in generator.build_prompt("A", "d").lower()
    assert "no more than 15" in generator.build_prompt("B", "d").lower()


def test_count_sources(tmp_path):
    import main
    roles = tmp_path / "roles.csv"
    roles.write_text("role,description,count\nA,Does a,3\nB,Does b,\n")
    gt = tmp_path / "gt.csv"
    gt.write_text("role,permission,description\nA,p1,x\nA,p2,y\nB,p3,z\n")
    cfg = make_config(tmp_path, PERMISSION_COUNT_MODE="per-role", ROLES_FILE=str(roles), GROUND_TRUTH_FILE=str(gt))

    cfg.PERMISSION_COUNT_SOURCE = "roles-file"
    assert main.permission_counts(cfg, log=lambda *_: None) == {"A": 3}
    cfg.PERMISSION_COUNT_SOURCE = "ground-truth"
    assert main.permission_counts(cfg, log=lambda *_: None) == {"A": 2, "B": 1}
    assert cfg.generation_settings()["USES_GROUND_TRUTH_COUNTS"]
    cfg.PERMISSION_COUNTS = {"B": 6}                      # edited in the web UI: used as given
    assert main.permission_counts(cfg, log=lambda *_: None) == {"B": 6}
    cfg.PERMISSION_COUNT_MODE = "fixed"
    assert main.permission_counts(cfg) is None and not cfg.generation_settings()["USES_GROUND_TRUTH_COUNTS"]

    no_counts = tmp_path / "plain.csv"
    no_counts.write_text("role,description\nA,Does a\n")
    cfg = make_config(tmp_path, PERMISSION_COUNT_MODE="per-role", PERMISSION_COUNT_SOURCE="roles-file",
                      ROLES_FILE=str(no_counts))
    with pytest.raises(ValueError, match="count column"):
        main.permission_counts(cfg)


# --- generation and validation are separate ----------------------------------

def test_generation_reads_no_ground_truth_and_validation_does(tmp_path, monkeypatch):
    import main
    sbert = HashEmbedder()
    cfg = make_config(tmp_path, GENERATION_STRATEGY="rag", PERMISSION_COUNT_MODE="fixed", PERMISSION_COUNT=2,
                      GROUND_TRUTH_FILE=str(tmp_path / "does_not_exist.csv"))
    write_kb(cfg, sbert)
    roles = {"Helpdesk Administrator": "Reset passwords and read users.", "Groups Administrator": "Manage groups."}
    monkeypatch.setattr(LLMGenerator, "_call", lambda self, prompt: "- Read users\n- Reset passwords\n- Extra")
    monkeypatch.setattr(LLMGenerator, "connect", lambda self: None)

    llm_map = main.run_generation(cfg, sbert, roles, log=lambda *_: None)   # no ground-truth file
    assert set(llm_map) == set(roles) and all(len(p) <= 2 for p in llm_map.values())
    assert os.path.exists(cfg.GENERATION_SETTINGS_FILE)

    gt = tmp_path / "gt.csv"
    gt.write_text("role,permission,description\nHelpdesk Administrator,p1,Reset user passwords\n"
                  "Groups Administrator,p2,Create and manage groups\n")
    cfg.GROUND_TRUTH_FILE = str(gt)
    results = main.run_validation(cfg, sbert, with_report=False, log=lambda *_: None)
    assert set(results) == {"llm"}
    for r in results.values():
        assert r["summary_metrics"]["roles_compared"] == 2
        assert 0 <= r["summary_metrics"]["avg_alignment_score"] <= 1
