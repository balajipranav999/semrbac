"""Tests for the role annotator (role-quality scores). No model downloads needed."""

import os
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from semrbac.annotate import Config, annotate_catalogue, summarise, tier_cutoffs, to_tier

REPO_ROOT = Path(__file__).resolve().parent.parent

SETTINGS = SimpleNamespace(EMBEDDING_BACKEND="tfidf", EMBEDDING_MODEL=None, TIER_METHOD="fixed",
                           TIER_QUANTILES=[0.33, 0.67], COHESION_CUTOFFS={"HIGH": 0.5, "MID": 0.2},
                           ALIGNMENT_CUTOFFS={"HIGH": 0.5, "MID": 0.2}, BROAD_MIN_PERMISSIONS=3,
                           OFF_PURPOSE_EXAMPLES=2)

PERMS = pd.DataFrame([
    ("BucketReader", "s3:GetObject", "read objects from a storage bucket"),
    ("BucketReader", "s3:ListBucket", "list objects in a storage bucket"),
    ("Mixed", "s3:GetObject", "read objects from a storage bucket"),
    ("Mixed", "ec2:RunInstances", "launch virtual machine instances"),
    ("Mixed", "sns:Publish", "send a notification message to a topic"),
    ("Single", "iam:GetUser", "read details of an identity user"),
], columns=["Role", "Permission", "description"])
ROLE_TEXT = {"BucketReader": "read and list objects in storage bucket",
             "Mixed": "manage billing invoices",
             "Single": "read identity user details"}


def test_scores_tiers_and_flags():
    table, cutoffs = annotate_catalogue(PERMS, ROLE_TEXT, SETTINGS, holders={"BucketReader": 3, "Mixed": 0})
    row = table.set_index("role")
    # Related permissions -> higher cohesion than an unrelated mix.
    assert row.loc["BucketReader", "cohesion"] > row.loc["Mixed", "cohesion"]
    # A 1-permission role gets no cohesion score.
    assert pd.isna(row.loc["Single", "cohesion"]) and "single-permission" in row.loc["Single", "flags"]
    # A role whose description has nothing to do with its permissions is off-purpose.
    assert row.loc["Mixed", "alignment_tier"] == "LOW" and "off-purpose" in row.loc["Mixed", "flags"]
    # 3 unrelated permissions with LOW cohesion -> broad; held by nobody -> unused.
    assert "broad" in row.loc["Mixed", "flags"] and "unused" in row.loc["Mixed", "flags"]
    assert row.loc["BucketReader", "flags"] == ""
    s = summarise(table, cutoffs)
    assert s["roles"] == 3 and s["cohesion"]["scored_roles"] == 2


def test_quantile_and_fixed_cutoffs():
    values = pd.Series([0.1, 0.2, 0.3, 0.4, 0.5, None])
    q = tier_cutoffs(values, "quantile", [0.33, 0.67], None)
    assert q["MID"] < q["HIGH"]
    assert tier_cutoffs(values, "fixed", None, {"HIGH": 0.6, "MID": 0.2}) == {"HIGH": 0.6, "MID": 0.2}
    cut = {"HIGH": 0.5, "MID": 0.3}
    assert [to_tier(v, cut) for v in (0.7, 0.4, 0.1, None)] == ["HIGH", "MID", "LOW", None]


@pytest.mark.parametrize("name", ["azure", "aws", "quickstart_aws_tfidf"])
def test_annotate_configs_load(name):
    cfg = Config().load_json(str(REPO_ROOT / "configs" / "annotate" / f"{name}.json"))
    assert cfg.CONFIG_NAME == name and os.path.exists(cfg.PERMISSIONS_FILE)


def test_aws_files_have_expected_shape():
    p = pd.read_csv(REPO_ROOT / "data" / "aws" / "AWS_Permission_Assignment.csv")
    r = pd.read_csv(REPO_ROOT / "data" / "aws" / "AWS_Role_Descriptions.csv")
    assert list(p.columns) == ["role", "permission(action)", "description"]
    assert p["role"].nunique() == 20 and set(r["role"]) == set(p["role"])
    assert not p.duplicated(["role", "permission(action)"]).any()
