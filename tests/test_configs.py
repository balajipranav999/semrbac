"""Every shipped JSON config must load and pass validation."""

import json
import os
from pathlib import Path

import pytest

from semrbac.annotate import Config as AnnotateConfig
from semrbac.baselines.config import Config as BaselineConfig
from semrbac.data import REPO_ROOT
from semrbac.miner.config import Config as MinerConfig

CONFIGS = Path(REPO_ROOT, "configs")
MINER_CONFIGS = sorted((CONFIGS / "miner").glob("*.json"))
BASELINE_CONFIGS = sorted((CONFIGS / "baselines").glob("*.json"))
EVALUATE_CONFIGS = sorted((CONFIGS / "evaluate").glob("*.json"))
ANNOTATE_CONFIGS = sorted((CONFIGS / "annotate").glob("*.json"))


def test_configs_exist():
    assert MINER_CONFIGS and BASELINE_CONFIGS and EVALUATE_CONFIGS and ANNOTATE_CONFIGS


def test_every_notebook_has_a_config():
    notebooks = {p.stem for p in Path(REPO_ROOT, "notebooks").rglob("*.ipynb") if p.stem[:3] in ("MM_", "UM_")}
    assert len(notebooks) == 10
    for nb in notebooks - {"MM_sbert_hierarchy"}:      # its mining part = modified_sbert.json
        assert any(nb in p.read_text(encoding="utf-8") for p in MINER_CONFIGS), nb


@pytest.mark.parametrize("path", MINER_CONFIGS + EVALUATE_CONFIGS, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_miner_and_evaluate_config_loads(path):
    # python -m semrbac.evaluate reads its configs with the miner's Config class
    cfg = MinerConfig().load_json(str(path))          # also runs validate()
    assert cfg.CONFIG_NAME == path.stem
    assert os.path.exists(cfg.USERS_FILE) and os.path.exists(cfg.PERMISSIONS_FILE)


@pytest.mark.parametrize("path", ANNOTATE_CONFIGS, ids=lambda p: p.stem)
def test_annotate_config_loads(path):
    cfg = AnnotateConfig().load_json(str(path))
    assert cfg.CONFIG_NAME == path.stem


@pytest.mark.parametrize("path", BASELINE_CONFIGS, ids=lambda p: p.stem)
def test_baseline_config_loads(path):
    cfg = BaselineConfig().load_json(str(path))
    assert cfg.CONFIG_NAME == path.stem


def test_extends_and_unknown_keys(tmp_path):
    (tmp_path / "parent.json").write_text(json.dumps({"NUM_CLUSTERS": 7, "DELTA": 0.2}))
    (tmp_path / "child.json").write_text(json.dumps({"extends": "parent.json", "_comment": "x", "DELTA": 0.3}))
    cfg = MinerConfig().load_json(str(tmp_path / "child.json"))
    assert (cfg.CONFIG_NAME, cfg.NUM_CLUSTERS, cfg.DELTA) == ("child", 7, 0.3)

    (tmp_path / "typo.json").write_text(json.dumps({"NUM_CLUSTER": 5}))
    with pytest.raises(KeyError):
        MinerConfig().load_json(str(tmp_path / "typo.json"))

    (tmp_path / "bad.json").write_text(json.dumps({"METRIC": "alpha"}))
    with pytest.raises(ValueError):
        MinerConfig().load_json(str(tmp_path / "bad.json"))


def test_no_secrets_in_configs():
    for path in CONFIGS.rglob("*.json"):
        text = path.read_text(encoding="utf-8").lower()
        assert "sk-" not in text and "api_key\"" not in text, path
