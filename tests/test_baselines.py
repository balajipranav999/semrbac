"""Tests for the baselines. The LLM baselines are tested by replaying saved answers (no LLM call)."""

import json
from types import SimpleNamespace

import pandas as pd

from semrbac.baselines.boolean import mine_boolean
from semrbac.baselines.llm import mine_llm, parse_roles, permission_ids
from semrbac.baselines.llm_upa import build_upa_prompt, user_set_lines
from semrbac.baselines.syntactic import mine_syntactic
from semrbac.evaluate.coverage import reconstruction

R = frozenset
UPA = {"u1": {"a", "b"}, "u2": {"a", "b"}, "u3": {"a", "b", "c", "d"}, "u4": {"c", "d"}}
DESCRIPTIONS = pd.DataFrame({"Permission": ["a", "b", "c", "d"],
                             "description": ["read mail", "send mail", "reset password", "create user"]})


def test_syntactic_covers_everything():
    roles = mine_syntactic(UPA, delta=0.0)
    assert set(roles) == {R("ab"), R("cd")}
    assert reconstruction(UPA, roles)["false_negatives"] == 0


def test_boolean_finds_the_two_true_roles_without_false_positives():
    roles, assignment = mine_boolean(UPA, tau=0.8)
    assert set(roles) == {R("ab"), R("cd")}
    rec = reconstruction(UPA, roles, assignment)
    assert rec["false_positives"] == 0 and rec["false_negatives"] == 0


def test_boolean_can_add_access_when_that_pays_off():
    # u4 lacks only "d" from a frequent role; with a small penalty the Boolean baseline gives it anyway.
    upa = {"u1": {"a", "b", "c", "d"}, "u2": {"a", "b", "c", "d"}, "u3": {"a", "b", "c", "d"}, "u4": {"a", "b", "c"}}
    roles, assignment = mine_boolean(upa, tau=0.75, bonus=1.0, penalty=0.5, max_roles=1)
    assert roles == [R("abcd")] and reconstruction(upa, roles, assignment)["false_positives"] == 1


def test_parse_roles_maps_ids_and_counts_unknown():
    ids = permission_ids(DESCRIPTIONS)
    answer = 'Sure! {"roles": [{"name": "Mail", "permissions": ["P1", "p2"]}, ' \
             '{"name": "Admin", "permissions": ["P3", "P9", "d"]}, {"name": "Empty", "permissions": []}]}'
    roles, notes = parse_roles(answer, ids)
    assert roles == [("Mail", R("ab")), ("Admin", R("cd"))]
    assert notes == {"parsed": True, "unknown_ids": 1, "empty_roles": 1}
    assert parse_roles("no json here", ids)[0] == []


def test_upa_prompt_lists_distinct_user_sets():
    ids = permission_ids(DESCRIPTIONS)
    lines = user_set_lines(["a", "b", "c", "d"], ids, UPA).splitlines()
    assert lines == ["2 users: P1, P2", "1 user: P1, P2, P3, P4", "1 user: P3, P4"]
    prompt = build_upa_prompt(["a", "b", "c", "d"], ids, dict(zip("abcd", DESCRIPTIONS["description"])),
                              "Microsoft Azure", UPA)
    assert "USER PERMISSION SETS" in prompt and "P3: c - reset password" in prompt


def test_llm_baseline_replays_saved_answers(tmp_path):
    replay = tmp_path / "replay"
    replay.mkdir()
    (replay / "batch_01.txt").write_text(json.dumps({"roles": [{"name": "Mail", "permissions": ["P1", "P2"]}]}))
    (replay / "batch_02.txt").write_text(json.dumps({"roles": [{"name": "Users", "permissions": ["P3", "P4"]}]}))
    config = SimpleNamespace(MAX_PERMISSIONS_PER_PROMPT=2, PLATFORM_NAME="Microsoft Azure", REPLAY_DIR=str(replay))
    roles, names, log = mine_llm(DESCRIPTIONS, config, str(tmp_path / "out"), user_perms=UPA)
    assert roles == [R("ab"), R("cd")] and names == ["Mail", "Users"]
    assert log["permissions_in_no_role"] == 0 and len(log["batches"]) == 2
    assert (tmp_path / "out" / "prompts" / "batch_02.txt").exists()
