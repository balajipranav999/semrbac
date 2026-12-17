"""The LLM baselines (from saved answers, no model call), scored like every other method."""

import json
from pathlib import Path

import pandas as pd
import pytest

from semrbac.baselines import BASELINES
from semrbac.baselines.__main__ import main as baselines_main
from semrbac.baselines.config import RUNS, Config
from semrbac.baselines.llm import build_prompt, mine_llm, parse_roles
from semrbac.shared import REPO_ROOT

UPA = {"u1": {"a", "b"}, "u2": {"a", "b", "c"}, "u3": {"c", "d"}, "u4": {"c", "d"}}
PD = pd.DataFrame({"Permission": ["a", "b", "c", "d"],
                   "description": ["Read users", "Update users", "Read groups", "Update groups"]})
RELEASED = Path(REPO_ROOT, "data", "synthetic", "azure_baselines_llama3.1-8b")


def test_only_llm_baselines():
    assert BASELINES == ("llm", "llm_with_upa")
    assert list(RUNS) == list(BASELINES)



def test_llm_prompt_ids_and_upa_block():
    ids = {p: f"P{i}" for i, p in enumerate(PD["Permission"], 1)}
    plain = build_prompt(PD, ids, "Azure")
    with_upa = build_prompt(PD, ids, "Azure", UPA)
    assert "P1: a - Read users" in plain and "users:" not in plain
    assert "- 2 users: P3, P4" in with_upa


@pytest.mark.parametrize("answer, expected", [
    ('{"roles": [{"name": "Users", "permissions": ["P1", "P2"]}]}', [["P1", "P2"]]),
    ('Sure: {"roles": [{"name": "X", "permissions": ["P3"]}]}', [["P3"]]),
    ("not json", None)])
def test_parse_roles(answer, expected):
    parsed = parse_roles(answer)
    assert (None if parsed is None else [r["permissions"] for r in parsed]) == expected


def test_llm_saved_answers_map_ids_and_log_problems(tmp_path):
    run = tmp_path / "saved_run"
    (run / "responses").mkdir(parents=True)
    (run / "prompts").mkdir()
    (run / "responses" / "batch_1.json").write_text(json.dumps({"roles": [
        {"name": "User admin", "permissions": ["P1", "P2"]},
        {"name": "Group reader", "permissions": ["P3", "P99"]}]}))
    (run / "prompts" / "batch_1.txt").write_text("the prompt that was sent")
    cfg = Config()
    roles, names, log = mine_llm(PD, cfg, str(tmp_path / "out"), saved_answers=str(run))
    assert roles == [frozenset({"a", "b"}), frozenset({"c"})] and names == ["User admin", "Group reader"]
    assert (log["unknown_ids"], log["permissions_in_no_role"], log["unparseable_answers"]) == (1, 1, 0)
    assert log["from_saved_answers"] is True
    # the saved prompt is kept, not rebuilt
    assert (tmp_path / "out" / "prompts" / "batch_1.txt").read_text() == "the prompt that was sent"


@pytest.mark.parametrize("name", BASELINES)
def test_baseline_runs_match_baselines(name):
    assert Config.for_run(RUNS, name).BASELINE == name


@pytest.mark.parametrize("name", BASELINES)
def test_released_llm_answers_give_released_roles(name, tmp_path):
    # The roles come from the saved answers alone; the user file (not public, available on request)
    # only adds the UPA to the rebuilt llm_with_upa prompts, so it is used when present.
    import os
    from semrbac.evaluate.report import user_permissions
    from semrbac.miner.common import load_data
    cfg = Config.for_run(RUNS, name)
    perm = pd.read_csv(cfg.PERMISSIONS_FILE).rename(columns={"permission(action)": "Permission"})
    PD_real = perm[["Permission", "description"]].drop_duplicates(subset=["Permission"])
    users = None
    if name == "llm_with_upa" and os.path.exists(cfg.USERS_FILE):
        users = user_permissions(load_data(cfg.PERMISSIONS_FILE, cfg.USERS_FILE)[2])
    roles, _, _ = mine_llm(PD_real, cfg, str(tmp_path), users, saved_answers=str(RELEASED / name))
    assert [sorted(r) for r in roles] == json.loads((RELEASED / name / "roles.json").read_text(encoding="utf-8"))


def test_saved_answers_need_a_saved_run(tmp_path):
    with pytest.raises(FileNotFoundError):
        baselines_main(["--run", "llm", "--saved-answers", str(tmp_path)])
    with pytest.raises(SystemExit):
        baselines_main(["--run", "llm", "llm_with_upa", "--saved-answers", str(tmp_path)])
