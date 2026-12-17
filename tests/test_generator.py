"""RBAC Role Permission Generator: knowledge-base extraction, prompts, and the separation of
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
from utils_data import (clean_llm_response, ground_truth_counts, load_role_counts,  # noqa: E402
                        load_role_descriptions, load_role_permissions)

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


def test_csv_catalogue_context_column(tmp_path):
    path = tmp_path / "catalogue.csv"
    path.write_text("action,description,service\ns3:GetObject,Read an object,s3\n")
    entries = kb.extract_entries(str(path), log=lambda *_: None, context_column="service")
    assert entries == [{"name": "s3:GetObject", "text": "Read an object", "context": "s3"}]
    assert kb.embedding_text(entries[0]) == "s3: Read an object"          # embedded with its service
    assert kb.embedding_text({"name": None, "text": "Read"}) == "Read"
    with pytest.raises(ValueError):
        kb.extract_entries(str(path), log=lambda *_: None, context_column="missing")


def test_csv_catalogue_context_column(tmp_path):
    path = tmp_path / "catalogue.csv"
    path.write_text("action,description,service\ns3:GetObject,Read an object,s3\n")
    entries = kb.extract_entries(str(path), log=lambda *_: None, context_column="service")
    assert entries == [{"name": "s3:GetObject", "text": "Read an object", "context": "s3"}]
    assert kb.embedding_text(entries[0]) == "s3: Read an object"
    assert kb.embedding_text({"name": None, "text": "Read"}) == "Read"
    with pytest.raises(ValueError):
        kb.extract_entries(str(path), log=lambda *_: None, context_column="missing")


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
    assert far["match_f1"] == 0.0                              # paired, but not close enough
    assert far["recall"] == pytest.approx(far["alignment_score"])   # one pair: recall = its similarity


def test_precision_is_alignment_recall_divides_by_real():
    from pipeline_validation import ValidationPipeline
    # the case that gave 100% before: as many generated as real permissions, every one paired
    m = ValidationPipeline.pair_metrics([0.9, 0.5, 0.4], 3, 3, 0.7)
    assert m["precision"] == pytest.approx(0.6) and m["recall"] == pytest.approx(0.6)
    assert m["alignment_score"] == pytest.approx(0.6) and m["f1"] == pytest.approx(0.6)
    # 4 generated, 2 real: 2 pairs; precision = S / pairs, recall = S / real
    m = ValidationPipeline.pair_metrics([1.0, 0.8], 4, 2, 0.7)
    assert m["precision"] == pytest.approx(0.9) and m["recall"] == pytest.approx(0.9)
    assert m["match_precision"] == 0.5 and m["match_recall"] == 1.0
    # 2 generated, 4 real: recall counts the 2 missing real permissions as 0
    m = ValidationPipeline.pair_metrics([1.0, 0.8], 2, 4, 0.7)
    assert m["precision"] == pytest.approx(0.9) and m["recall"] == pytest.approx(0.45)
    assert m["f1"] == pytest.approx(0.6)
    assert m["precision"] == m["alignment_score"]


def test_rescore_saved_results(tmp_path):
    from pipeline_validation import rescore_results
    path = tmp_path / "validation_results_x.json"
    path.write_text(json.dumps({"summary_metrics": {"match_threshold": 0.7, "avg_precision": 1.0},
                                "detailed_results_by_role": {"R": {
                                    "precision": 1.0, "recall": 1.0, "Predicted Count": 2, "Ground Truth Count": 4,
                                    "Matched Pairs": [{"predicted": "a", "ground_truth": "b", "similarity": 0.8},
                                                      {"predicted": "c", "ground_truth": "d", "similarity": 0.6}]}}}))
    s = rescore_results(str(path))
    assert s["avg_precision"] == pytest.approx(0.7) and s["avg_recall"] == pytest.approx(0.35)
    assert json.loads(path.read_text())["detailed_results_by_role"]["R"]["f1"] == pytest.approx(0.4667, abs=1e-4)


def test_summary_f1_is_harmonic_mean_of_average_precision_and_recall():
    import pandas as pd
    from pipeline_validation import summarise
    cols = {"alignment_score": [0.9, 0.9], "precision": [0.9, 0.9], "recall": [0.9, 0.9], "f1": [0.9, 0.9],
            "match_precision": [1, 1], "match_recall": [1, 1], "match_f1": [1, 1],
            "Predicted Count": [1, 1], "Ground Truth Count": [1, 1]}
    assert summarise(pd.DataFrame(cols), 0.7)["avg_f1"] == pytest.approx(0.9)     # P = R = 0.9 -> F1 = 0.9
    cols.update(precision=[1.0, 0.6], recall=[0.2, 0.8], f1=[1 / 3, 24 / 35])
    s = summarise(pd.DataFrame(cols), 0.7)
    assert s["avg_f1"] == pytest.approx(2 * 0.8 * 0.5 / 1.3)
    assert s["mean_role_f1"] == pytest.approx((1 / 3 + 24 / 35) / 2)


def test_validation_summary(tmp_path):
    from pipeline_validation import ValidationPipeline
    gt = tmp_path / "gt.csv"
    gt.write_text("role,permission,description\n"
                  "Reader,p1,read all users\nReader,p2,read all groups\n"
                  "Billing,p3,pay the invoices\nBilling,p4,read the invoices\n")
    generated = tmp_path / "gen.json"
    generated.write_text(json.dumps({"Reader": ["read all users", "launch the rockets", "pay the invoices"],
                                     "Billing": ["pay the invoices", "read the invoices"], "Other": ["x"]}))
    cfg = make_config(tmp_path, MATCH_THRESHOLD=0.7, GROUND_TRUTH_FILE=str(gt))
    r = ValidationPipeline(cfg, HashEmbedder(), str(generated), str(tmp_path / "res.json"), log=lambda *_: None).run()
    s, a = r["summary_metrics"], r["advanced_metrics"]
    assert s["roles_compared"] == 2 and s["roles_without_ground_truth"] == 1
    assert r["detailed_results_by_role"]["Billing"]["match_f1"] == pytest.approx(1)
    assert 0 < s["avg_match_f1"] < 1 and s["avg_predicted_count"] == pytest.approx(2.5)
    assert 0 < a["keyword_jaccard"] <= 1 and a["js_divergence"] >= 0
    assert a["generated_unique_permissions"] == 4 and a["generated_total_assignments"] == 5


def test_role_is_never_its_own_example(tmp_path):
    cfg = make_config(tmp_path, GENERATION_STRATEGY="few-shot", FEW_SHOT_ROLES=5)
    examples = {"A": ["secret-a"], "B": ["perm-b"], "C": ["perm-c"]}
    for seed in range(5):
        cfg.RANDOM_SEED = seed
        assert "secret-a" not in LLMGenerator(cfg, examples=examples).build_prompt("A", "desc")


def test_similar_selection_picks_closest_descriptions(tmp_path):
    examples = {"Groups Admin": ["Create groups"], "Group Reader": ["Read groups"],
                "Billing Admin": ["Pay invoices"], "Mail Admin": ["Send mail"]}
    descriptions = {"Groups Admin": "Create and manage all groups.", "Group Reader": "Read all groups.",
                    "Billing Admin": "Pay invoices and manage billing.", "Mail Admin": "Send mail as any user."}
    cfg = make_config(tmp_path, GENERATION_STRATEGY="few-shot", FEW_SHOT_ROLES=2, FEW_SHOT_SELECTION="similar")
    generator = LLMGenerator(cfg, sbert_model=HashEmbedder(), examples=examples, role_descriptions=descriptions)
    chosen = generator.example_roles("Groups Admin", "Create and manage all groups.")
    assert "Groups Admin" not in chosen and chosen[0] == "Group Reader" and len(chosen) == 2
    # the same roles in every call (no randomness), and the setting is recorded
    assert generator.example_roles("Groups Admin", "Create and manage all groups.") == chosen
    assert cfg.generation_settings()["FEW_SHOT_SELECTION"] == "similar"
    with pytest.raises(ValueError, match="Sentence-BERT"):
        LLMGenerator(cfg, examples=examples)


def test_scenarios_include_similar_selection():
    import run_scenarios
    names = run_scenarios.scenarios()
    assert len(names) == 32 and "rag-few-shot-similar__per-role-gt" in names
    assert names[:4] == ["zero-shot__per-role-gt", "few-shot__per-role-gt", "rag__per-role-gt",
                         "rag-few-shot__per-role-gt"]
    cfg = run_scenarios.make_config("few-shot-similar__range", "out", 0, "llama3.1:8b")
    assert (cfg.GENERATION_STRATEGY, cfg.FEW_SHOT_SELECTION, cfg.PERMISSION_COUNT_MODE) == ("few-shot", "similar", "range")
    cfg = run_scenarios.make_config("rag-few-shot-noseed__per-role-gt", "out", 0, "llama3.1:8b")
    assert (cfg.GENERATION_STRATEGY, cfg.FEW_SHOT_SELECTION) == ("rag-few-shot", "random-unseeded")
    cfg = run_scenarios.make_config("few-shot__range", "out", 0, "llama3.1:8b")
    assert cfg.FEW_SHOT_SELECTION == "random"


def test_unseeded_selection_changes_between_runs(tmp_path):
    examples = {f"Role {i}": [f"Do {i}"] for i in range(30)}
    picks = {}
    for selection in ("random", "random-unseeded"):
        cfg = make_config(tmp_path, GENERATION_STRATEGY="few-shot", FEW_SHOT_ROLES=2, FEW_SHOT_SELECTION=selection)
        picks[selection] = {tuple(LLMGenerator(cfg, examples=examples).example_roles("Role 0", "d"))
                            for _ in range(5)}
    assert len(picks["random"]) == 1           # seeded: the same examples in every run
    assert len(picks["random-unseeded"]) > 1   # no seed: they change


def test_resume_reuses_drafts_with_the_same_prompt(tmp_path, monkeypatch):
    from pipeline_generation import GenerationPipeline
    examples = {f"Role {i}": [f"Do {i}"] for i in range(10)}
    roles = {f"Role {i}": f"Description {i}" for i in range(4)}
    calls = []
    monkeypatch.setattr(LLMGenerator, "connect", lambda self: None)
    monkeypatch.setattr(LLMGenerator, "_call", lambda self, prompt: calls.append(prompt) or f"- P{len(calls)}")

    def drafts(**overrides):
        cfg = make_config(tmp_path, GENERATION_STRATEGY="few-shot", NUM_ROLES=0, PERMISSION_COUNT_MODE="auto",
                          **overrides)
        cfg.ensure_output_dirs()
        generator = LLMGenerator(cfg, examples=examples, role_descriptions=roles)
        return GenerationPipeline(cfg, HashEmbedder(), generator, roles, log=lambda *_: None).generate_drafts()

    first = drafts()
    prompts = list(calls)
    from utils_data import safe_filename
    cfg = make_config(tmp_path)
    os.remove(os.path.join(cfg.DRAFT_PERMISSIONS_DIR, safe_filename("Role 3") + ".txt"))   # stopped in the last role
    calls.clear()
    resumed = drafts(RESUME_DRAFTS=True)
    assert calls == prompts[3:]                       # only the missing role is asked again, with the same prompt
    assert {r: resumed[r] for r in list(roles)[:3]} == {r: first[r] for r in list(roles)[:3]}
    calls.clear()
    drafts()                                          # without RESUME_DRAFTS every role is asked again
    assert len(calls) == 4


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
    counts = tmp_path / "counts.csv"
    counts.write_text("role,count\nA,2\nB,1\n")
    cfg = make_config(tmp_path, PERMISSION_COUNT_MODE="per-role", ROLES_FILE=str(roles), COUNTS_FILE=str(counts),
                      GROUND_TRUTH_FILE=str(tmp_path / "does_not_exist.csv"))   # generation never opens it

    cfg.PERMISSION_COUNT_SOURCE = "roles-file"
    assert main.permission_counts(cfg, log=lambda *_: None) == {"A": 3}
    cfg.PERMISSION_COUNT_SOURCE = "ground-truth"
    assert main.permission_counts(cfg, log=lambda *_: None) == {"A": 2, "B": 1} == ground_truth_counts(gt)
    assert cfg.generation_settings()["USES_GROUND_TRUTH_COUNTS"]
    assert cfg.generation_settings()["COUNTS_FILE"] == str(counts)
    cfg.COUNTS_FILE = str(gt)                             # a permissions file has no count column
    with pytest.raises(ValueError, match="COUNTS_FILE"):
        main.permission_counts(cfg, log=lambda *_: None)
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


def test_bundled_counts_file_matches_ground_truth():
    cfg = Config()
    counts = load_role_counts(cfg.COUNTS_FILE)
    assert counts == ground_truth_counts(cfg.GROUND_TRUTH_FILE)
    assert set(counts) == set(load_role_descriptions(cfg.ROLES_FILE))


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
