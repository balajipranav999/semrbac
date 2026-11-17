"""Create or verify SHA-256 checksums for the released data.

A checksum is a short "fingerprint" computed from a file's bytes. If even one
byte of the file changes, the fingerprint changes. Each SHA256SUMS file lists
the fingerprint of every released file in its folder, so anyone can confirm
they have exactly the data the paper used (not a corrupted or edited copy).

Usage:
    python scripts/checksums.py --verify   # check files against SHA256SUMS (default)
    python scripts/checksums.py --write    # regenerate SHA256SUMS after an intended data change
"""

import argparse
import hashlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
# Each data folder gets its own SHA256SUMS file covering everything below it.
# A folder with no data yet (only a datasheet) is skipped.
CHECKSUM_DIRS = [REPO_ROOT / "data" / name for name in ("azure", "aws", "synthetic")]
SUMS_NAME = "SHA256SUMS"
SKIP_NAMES = {SUMS_NAME, "DATASHEET.md", "README.md", ".DS_Store", "Thumbs.db"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tracked_files(folder: Path):
    return sorted(
        p for p in folder.rglob("*")
        if p.is_file() and p.name not in SKIP_NAMES
    )


def write(folder: Path) -> None:
    lines = [f"{sha256(p)}  {p.relative_to(folder).as_posix()}" for p in tracked_files(folder)]
    (folder / SUMS_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(lines)} checksums -> {(folder / SUMS_NAME).relative_to(REPO_ROOT)}")


def verify(folder: Path) -> bool:
    sums_file = folder / SUMS_NAME
    if not sums_file.exists():
        print(f"MISSING {sums_file.relative_to(REPO_ROOT)}")
        return False
    ok = True
    expected = {}
    for line in sums_file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split("  ", 1)
            expected[name] = digest
    for name, digest in expected.items():
        path = folder / name
        if not path.exists():
            print(f"MISSING  {name}")
            ok = False
        elif sha256(path) != digest:
            print(f"CHANGED  {name}")
            ok = False
    extra = {p.relative_to(folder).as_posix() for p in tracked_files(folder)} - set(expected)
    for name in sorted(extra):
        print(f"UNLISTED {name}")
    print(f"{'OK ' if ok else 'FAIL'} {folder.relative_to(REPO_ROOT)} ({len(expected)} files)")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true", help="regenerate SHA256SUMS")
    group.add_argument("--verify", action="store_true", help="verify against SHA256SUMS (default)")
    args = parser.parse_args()

    if args.write:
        for folder in CHECKSUM_DIRS:
            if tracked_files(folder):
                write(folder)
            else:
                print(f"skip {folder.relative_to(REPO_ROOT)} (no data yet)")
        return 0
    results = []
    for folder in CHECKSUM_DIRS:
        if not tracked_files(folder) and not (folder / SUMS_NAME).exists():
            print(f"SKIP {folder.relative_to(REPO_ROOT)} (no data yet)")
            continue
        results.append(verify(folder))
    if all(results):
        print("\nAll data files are exactly the released versions.")
        return 0
    print("\nSome files differ from the released versions (see CHANGED / MISSING above)."
          "\nRe-download them, or, if you changed them on purpose, do not report results from them as the paper's.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
