"""Every named run in configs/<component>.json must build and pass validation."""

import json
import os
from pathlib import Path

import pytest

from semrbac import annotate
from semrbac.miner import config as miner_config
from semrbac.baselines import config as baselines_config
from semrbac.shared import CONFIG_DIR, is_private_users_file

COMPONENTS = {"miner": miner_config, "baselines": baselines_config, "annotate": annotate}
ALL_RUNS = [(c, name) for c, module in COMPONENTS.items() for name in module.RUNS]


def test_one_config_file_per_component():
    tracked = sorted(p.name for p in Path(CONFIG_DIR).glob("*.json"))
    assert tracked == ["annotate.json", "baselines.json", "miner.json"]
    for name in tracked:
        raw = json.loads(Path(CONFIG_DIR, name).read_text(encoding="utf-8"))
        assert raw["_about"], name
        text = json.dumps(raw).lower()
        assert "sk-" not in text and "api_key" not in text, name


def test_paper_runs_are_listed():
    assert len(miner_config.RUNS) == 15
    assert list(baselines_config.RUNS) == ["llm", "llm_with_upa"]
    assert list(annotate.RUNS) == ["azure", "aws", "azure_eval", "aws_eval", "quickstart_aws_tfidf"]
    for module in COMPONENTS.values():
        assert module.DEFAULT_RUN in module.RUNS


@pytest.mark.parametrize("component, name", ALL_RUNS, ids=lambda x: str(x))
def test_run_builds_and_validates(component, name):
    module = COMPONENTS[component]
    run = module.RUNS[name]
    assert run["about"], f"{component}/{name} has no about text"
    cfg = module.Config.for_run(module.RUNS, name)            # also runs validate()
    assert cfg.RUN_NAME == name
    for key, value in run.items():
        if key != "about":
            assert getattr(cfg, key) == value
            if key.endswith("_FILE") and value is not None:
                # the Azure user file is not public (available on request), so it may be absent
                assert os.path.isabs(value) and (os.path.exists(value) or is_private_users_file(value))


def test_runs_change_only_what_they_name():
    cfg = miner_config.Config.for_run(miner_config.RUNS, "modified_glove")
    default = miner_config.Config()
    assert (cfg.METRIC, cfg.EMBEDDING) == ("modified", "glove")
    assert (cfg.NUM_CLUSTERS, cfg.DELTA, cfg.STRATEGIES) == (default.NUM_CLUSTERS, default.DELTA, default.STRATEGIES)


def test_unknown_settings_runs_and_bad_values():
    cfg = miner_config.Config().update(NUM_CLUSTERS=7, DELTA=0.3)
    assert (cfg.NUM_CLUSTERS, cfg.DELTA) == (7, 0.3)
    with pytest.raises(KeyError):
        miner_config.Config().update(NUM_CLUSTER=5)
    with pytest.raises(KeyError):
        miner_config.Config.for_run(miner_config.RUNS, "no_such_run")
    with pytest.raises(ValueError):
        miner_config.Config.for_run({"bad": {"about": "x", "METRIC": "alpha"}}, "bad")


def test_cli_list_and_unknown_run(capsys):
    from semrbac.miner.__main__ import main as miner_main
    miner_main(["--list"])
    out = capsys.readouterr().out
    assert all(name in out for name in miner_config.RUNS)
    with pytest.raises(KeyError):
        miner_main(["--run", "no_such_run"])


def test_annotate_own_catalogue(tmp_path):
    cfg = annotate.own_catalogue(str(annotate.Config().PERMISSIONS_FILE), name="mycloud")
    assert (cfg.RUN_NAME, cfg.DATASET_NAME, cfg.ROLES_FILE, cfg.USERS_FILE) == ("mycloud", "mycloud", None, None)
    with pytest.raises(FileNotFoundError):
        annotate.own_catalogue(str(tmp_path / "missing.csv"))
