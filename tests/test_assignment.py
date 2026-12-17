"""User assignment (UA) of the generated roles: similarity, role groups, the
cluster and LLM methods, the saved files and the comparison with real UA.
Uses a word-hashing embedder and a fake language model, so nothing is downloaded."""

import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

GENERATOR_DIR = os.path.join(os.path.dirname(__file__), "..", "semrbac", "generator")
sys.path.insert(0, os.path.abspath(GENERATOR_DIR))

import pipeline_assignment as pa  # noqa: E402
from config import Config  # noqa: E402
from utils_data import load_user_assignments  # noqa: E402

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "azure")

ROLE_MAP = {
    "Reader A": ["read users", "read groups"],
    "Reader B": ["read users list", "read group members"],
    "Billing A": ["manage invoices", "pay invoices"],
    "Billing B": ["view invoices", "download invoices"],
}


class HashEmbedder:
    """Stands in for Sentence-BERT: normalised bag of hashed words."""

    def encode(self, texts, convert_to_tensor=False, show_progress_bar=False):
        from sklearn.feature_extraction.text import HashingVectorizer
        vecs = HashingVectorizer(n_features=512, alternate_sign=False).transform(list(texts)).toarray()
        return vecs / (np.linalg.norm(vecs, axis=1, keepdims=True) + 1e-12)


def make_config(tmp_path, **overrides):
    cfg = Config()
    cfg.OUTPUT_DIR = str(tmp_path / "out")
    cfg.NUM_USERS = 40
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return cfg


def run(cfg, role_map=ROLE_MAP, reference=None, llm_call=None):
    return pa.AssignmentPipeline(cfg, HashEmbedder(), role_map, log=lambda *_: None, llm_call=llm_call).run(reference)


# --- similarity and groups -------------------------------------------------------

def test_role_similarity_is_the_mean_pairwise_cosine_of_the_prototype():
    sim = pa.role_similarity(ROLE_MAP, HashEmbedder())
    embed = HashEmbedder()
    for a in ROLE_MAP:                                  # the prototype's role similarity, pair by pair
        for b in ROLE_MAP:
            pairs = [float(embed.encode([p])[0] @ embed.encode([q])[0]) for p in ROLE_MAP[a] for q in ROLE_MAP[b]]
            assert sim.loc[a, b] == pytest.approx(np.mean(pairs), abs=1e-9)
    assert sim.loc["Reader A", "Reader B"] > sim.loc["Reader A", "Billing A"]


def test_role_groups():
    sim = pa.role_similarity(ROLE_MAP, HashEmbedder())
    two = pa.cluster_roles(sim, num_clusters=2)
    assert two["Reader A"] == two["Reader B"] != two["Billing A"] == two["Billing B"]
    assert set(pa.cluster_roles(sim, num_clusters=1).values()) == {0}
    auto = pa.cluster_roles(sim, num_clusters=0)
    assert set(auto) == set(ROLE_MAP) and 1 <= len(set(auto.values())) <= len(ROLE_MAP)


# --- the cluster method -------------------------------------------------------------

@pytest.mark.parametrize("mode", ["spread", "cohesive"])
def test_limits_and_coverage(tmp_path, mode):
    cfg = make_config(tmp_path, UA_CLUSTER_MODE=mode, MIN_ROLES_PER_USER=1, MAX_ROLES_PER_USER=2, NUM_USERS=3)
    result = run(cfg)
    sizes = [len(r) for r in result["assignments"].values()]
    assert len(sizes) == 3 and all(1 <= n <= 2 for n in sizes)
    assert not result["uncovered_roles"] and not result["stats"]["roles_without_users"]   # 4 roles, 3 users
    assert run(cfg)["assignments"] == result["assignments"]                            # same seed, same users


def test_spread_and_cohesive_modes(tmp_path):
    common = dict(UA_NUM_CLUSTERS=2, MIN_ROLES_PER_USER=2, MAX_ROLES_PER_USER=2, UA_COVER_ALL_ROLES=False)
    group = {"Reader A": 0, "Reader B": 0, "Billing A": 1, "Billing B": 1}
    spread = run(make_config(tmp_path, UA_CLUSTER_MODE="spread", **common))["assignments"]
    cohesive = run(make_config(tmp_path, UA_CLUSTER_MODE="cohesive", **common))["assignments"]
    assert all(len({group[r] for r in roles}) == 2 for roles in spread.values())
    assert all(len({group[r] for r in roles}) == 1 for roles in cohesive.values())


def test_more_roles_than_room_are_reported(tmp_path):
    result = run(make_config(tmp_path, NUM_USERS=1, MIN_ROLES_PER_USER=1, MAX_ROLES_PER_USER=2))
    assert len(result["assignments"]["User_1"]) == 2 and len(result["uncovered_roles"]) == 2


def test_random_baseline_ignores_the_groups(tmp_path):
    cfg = make_config(tmp_path, UA_METHOD="random", NUM_USERS=400, MIN_ROLES_PER_USER=2, MAX_ROLES_PER_USER=2,
                      UA_COVER_ALL_ROLES=False)
    group = {"Reader A": 0, "Reader B": 0, "Billing A": 1, "Billing B": 1}
    same = [len({group[r] for r in roles}) == 1 for roles in run(cfg)["assignments"].values()]
    assert 0.2 < np.mean(same) < 0.47                  # uniform pairs: 2 of 6 are within one group
    assert run(cfg)["stats"]["users"] == 400 and "UA_CLUSTER_MODE" not in cfg.assignment_settings()


def test_ua_prompt_fits_the_context():
    many = {f"Role {i}": [f"permission {i}.{j} with a fairly long description" for j in range(10)] for i in range(115)}
    users = [f"User_{i}" for i in range(1, 26)]
    small, shown = pa.fit_ua_prompt(dict(list(many.items())[:5]), users, 1, 3, 10, "", 8192)
    assert shown == 10 and small == pa.build_ua_prompt(dict(list(many.items())[:5]), users, 1, 3, 10)
    prompt, shown = pa.fit_ua_prompt(many, users, 1, 3, 10, "", 8192)
    assert 0 < shown < 10 and len(prompt) <= 4 * (8192 - 40 * 25 - 200)
    assert all(f"Role {i}" in prompt for i in range(115))
    _, shown = pa.fit_ua_prompt(many, users, 1, 3, 10, "", 2000)
    assert shown == -1                                     # only the names fit


def test_ua_scenario_runner(tmp_path, monkeypatch):
    import run_ua_scenarios as runner
    scenarios = tmp_path / "scenarios"
    (scenarios / "zero-shot__range").mkdir(parents=True)
    (scenarios / "zero-shot__range" / "final_role_permission_map.json").write_text(json.dumps(ROLE_MAP))
    gt = tmp_path / "gt.csv"
    gt.write_text("role,permission,description\nReader A,p1,read users\nBilling A,p2,pay invoices\n")
    reference = tmp_path / "real.csv"
    reference.write_text('UserPrincipalName,DirectoryRoles\n1,"Reader A, Billing A"\n2,Reader A\n3,Other\n')

    maps = runner.role_maps(str(scenarios), str(gt))
    assert list(maps) == ["zero-shot__range", "ground-truth"]
    assert maps["ground-truth"] == {"Reader A": ["read users"], "Billing A": ["pay invoices"]}

    monkeypatch.setattr(runner, "load_sbert", lambda cfg: HashEmbedder())
    monkeypatch.setattr(runner.Config, "__init__", lambda self, _init=Config.__init__: (
        _init(self), setattr(self, "GROUND_TRUTH_FILE", str(gt)))[0])
    out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["run_ua_scenarios.py", "--scenarios", str(scenarios), "--out", str(out),
                                      "--methods", "random", "cluster-spread", "--seeds", "1", "2",
                                      "--reference", str(reference), "--no-mine"])
    runner.main()
    table = pd.read_csv(out / "summary.csv")
    assert len(table) == 4 and set(table["seeds"]) == {2}
    assert set(table["users"]) == {2}                  # as many users as real users holding one of the roles
    assert len(pd.read_csv(out / "summary_runs.csv")) == 8
    assert (out / "summary.md").read_text(encoding="utf-8").startswith("| Role map | UA method |")
    runner.main()                                      # finished runs are skipped
    assert len(pd.read_csv(out / "summary_runs.csv")) == 8
    argv = sys.argv[:]
    argv[argv.index("cluster-spread")] = "cluster-cohesive"
    monkeypatch.setattr(sys, "argv", [a for a in argv if a != "random"])
    runner.main()                                      # a later invocation adds to the summary
    table = pd.read_csv(out / "summary.csv")
    assert len(pd.read_csv(out / "summary_runs.csv")) == 12 and len(table) == 6
    assert list(table["role_map"])[-1] == "ground-truth"


# --- the LLM method ------------------------------------------------------------------

def test_llm_answer_is_parsed_and_repaired(tmp_path):
    prompts = []

    def fake_llm(prompt):
        prompts.append(prompt)
        return ("Here you go:\n- **User_1**: Reader A, Billing B\n2. User_2: reader b, Unknown Role, Billing A, "
                "Reader A\nUser_9: Reader A\n")

    cfg = make_config(tmp_path, UA_METHOD="llm", NUM_USERS=3, MIN_ROLES_PER_USER=1, MAX_ROLES_PER_USER=2,
                      UA_LLM_BATCH_SIZE=10, UA_COVER_ALL_ROLES=False)
    result = run(cfg, llm_call=fake_llm)
    assert len(prompts) == 1 and "User_1, User_2, User_3" in prompts[0] and "at most 2 roles" in prompts[0]
    assert all(name in prompts[0] for name in ROLE_MAP)
    a = result["assignments"]
    assert a["User_1"] == ["Reader A", "Billing B"]
    assert a["User_2"] == ["Reader B", "Billing A"]                 # cut at the maximum, in role-map order
    assert len(a["User_3"]) == 1                                    # missing in the answer: topped up
    assert result["repairs"] == {"unknown_role_names": 1, "users_missing": 1, "users_over_max": 1,
                                 "users_topped_up": 1}
    assert os.path.exists(os.path.join(cfg.ASSIGNMENT_DIR, "llm", "batch_1.answer.txt"))


def test_llm_users_are_sent_in_batches(tmp_path):
    prompts = []
    cfg = make_config(tmp_path, UA_METHOD="llm", NUM_USERS=5, UA_LLM_BATCH_SIZE=2)
    run(cfg, llm_call=lambda p: prompts.append(p) or "")
    assert len(prompts) == 3 and "Users: User_5" in prompts[-1]


# --- saved files ----------------------------------------------------------------------

def test_files_use_the_released_formats(tmp_path):
    from semrbac.shared import load_permissions, load_users
    cfg = make_config(tmp_path)
    result = run(cfg)
    users = load_users(cfg.USER_ASSIGNMENT_FILE)
    assert users.groupby("User")["Role"].apply(list).to_dict() == {
        u: rs for u, rs in result["assignments"].items() if rs}
    perms = load_permissions(cfg.PERMISSION_ASSIGNMENT_FILE)
    assert perms.groupby("Role")["description"].apply(list).to_dict() == ROLE_MAP
    upa = pd.read_csv(cfg.UPA_FILE, index_col=0)
    for user, roles in result["assignments"].items():
        assert set(upa.columns[upa.loc[user] == 1]) == {p for r in roles for p in ROLE_MAP[r]}
    assert load_user_assignments(cfg.UA_MATRIX_FILE) == result["assignments"]
    summary = json.load(open(cfg.ASSIGNMENT_SUMMARY_FILE, encoding="utf-8"))
    assert summary["settings"]["NUM_USERS"] == 40 and summary["stats"]["users"] == 40


def test_user_assignment_loader(tmp_path):
    packed = tmp_path / "packed.csv"
    packed.write_text('UserPrincipalName,DirectoryRoles\n1,"A, B, A"\n2,B\n3,\n')
    assert load_user_assignments(str(packed)) == {"1": ["A", "B"], "2": ["B"], "3": []}
    pairs = tmp_path / "pairs.csv"
    pairs.write_text("user,role\nu1,A\nu1,B\nu2,B\n")
    assert load_user_assignments(str(pairs)) == {"u1": ["A", "B"], "u2": ["B"]}
    released_file = os.path.join(DATA, "Azure_User_Assignment.csv")
    if os.path.exists(released_file):      # not public; available on request
        released = load_user_assignments(released_file)
        assert len(released) > 600 and all(isinstance(r, list) for r in released.values())


# --- comparison with real user assignments ------------------------------------------

def test_comparison_with_itself_and_with_unrelated_roles():
    real = {"1": ["Reader A", "Reader B"], "2": ["Billing A"], "3": ["Reader A"], "4": ["Billing B", "Billing A"]}
    same = pa.compare_with_reference(real, real, list(ROLE_MAP))
    assert same["shared_roles"] == 4 and same["roles_per_user"] == same["reference_roles_per_user"] == 1.5
    assert same["roles_per_user_distance"] == 0 and same["role_distribution_distance"] == 0
    assert same["role_popularity_spearman"] == pytest.approx(1.0) and same["co_assigned_pairs_jaccard"] == 1
    shuffled = {str(i): rs for i, rs in enumerate(reversed(list(real.values())))}     # users in another order
    assert pa.compare_with_reference(shuffled, real, list(ROLE_MAP)) == {**same, "generated_users": 4}
    other = pa.compare_with_reference(real, {"x": ["Global Administrator"]}, list(ROLE_MAP))
    assert other["shared_roles"] == 0 and "note" in other


def test_run_assignment_from_main(tmp_path):
    import main
    role_map_file = tmp_path / "roles.json"
    role_map_file.write_text(json.dumps(ROLE_MAP))
    reference = tmp_path / "real.csv"
    reference.write_text('UserPrincipalName,DirectoryRoles\n1,"Reader A, Reader B"\n2,Billing A\n3,Global Reader\n')
    cfg = make_config(tmp_path)
    result = main.run_assignment(cfg, HashEmbedder(), role_map_file=str(role_map_file),
                                 reference_file=str(reference), log=lambda *_: None)
    assert result["comparison"]["shared_roles"] == 3 and result["comparison"]["reference_users"] == 3
    with pytest.raises(FileNotFoundError):
        main.run_assignment(make_config(tmp_path / "empty"), HashEmbedder(), log=lambda *_: None)
