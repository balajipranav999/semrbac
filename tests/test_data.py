"""The released data files must match their SHA256SUMS exactly."""

import hashlib
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parent.parent / "data"
FOLDERS = sorted(p.parent for p in DATA.rglob("SHA256SUMS"))


def listed(folder: Path):
    for line in (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(None, 1)
            yield digest, name.lstrip("*")


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_checksums(folder):
    for digest, name in listed(folder):
        path = folder / name
        assert path.is_file(), f"missing: {path.relative_to(DATA)}"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"changed: {path.relative_to(DATA)}"


def test_every_dataset_has_checksums():
    assert {p.name for p in FOLDERS} >= {"azure", "aws", "synthetic"}


def test_knowledge_base_has_no_tenant_specific_actions():
    """Actions on a tenant's own permission grant policies can name the organisation."""
    import csv
    import json
    import re

    import numpy as np

    kb = DATA / "azure" / "knowledge_base"
    custom = re.compile(r"managePermissionGrantsFor(All|Self)\.(?!microsoft-)")
    with open(kb / "entra_resource_actions.csv", encoding="utf-8") as f:
        actions = [row["action"] for row in csv.DictReader(f)]
    chunks = json.loads((kb / "entra_actions_chunks.json").read_text(encoding="utf-8"))
    assert not [a for a in actions if custom.search(a)]
    assert not [c["name"] for c in chunks if custom.search(c["name"])]
    assert len(actions) == len(chunks) == np.load(kb / "entra_actions_embeddings.npy").shape[0]
