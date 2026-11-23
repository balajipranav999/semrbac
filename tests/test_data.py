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
