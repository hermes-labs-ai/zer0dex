"""Exercise the standalone snapshot example without site packages."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from zer0dex.seed import collect_files

SCRIPT = Path(__file__).resolve().parents[1] / "examples" / "seed_drift.py"


def run(root: Path, action: str, manifest: Path, expected: int = 0) -> str:
    result = subprocess.run(
        [sys.executable, "-I", "-S", SCRIPT, action, root, manifest],
        cwd=root.parent,
        check=False,
        text=True,
        capture_output=True,
    )
    assert result.returncode == expected, result
    return result.stdout


def test_compare_directory(tmp_path: Path) -> None:
    tmp_path = tmp_path.resolve()
    notes = tmp_path / "notes"
    nested = notes / "private"
    nested.mkdir(parents=True)
    manifest = tmp_path / "seed.json"
    original = notes / "atlas.md"
    original.write_text("Deploy to staging.", encoding="utf-8")
    removed = nested / "old.md"
    removed.write_text("Outdated", encoding="utf-8")
    (notes / "skip.txt").write_text("skip", encoding="utf-8")
    assert json.loads(run(notes, "snapshot", manifest)) == {"recorded": 2}
    baseline = manifest.read_text()
    assert "staging" not in baseline and str(tmp_path) not in baseline
    assert sorted(json.loads(baseline)["files"]) == sorted(
        p.relative_to(notes).as_posix() for p in collect_files([notes])
    )
    assert not any(json.loads(run(notes, "check", manifest)).values())
    original.write_text("Deploy to production.", encoding="utf-8")
    removed.unlink()
    (nested / "new.md").write_text("Added", encoding="utf-8")
    assert json.loads(run(notes, "check", manifest, 1)) == {
        "added": ["private/new.md"],
        "changed": ["atlas.md"],
        "removed": ["private/old.md"],
    }
    run(notes, "snapshot", manifest, 2)
    assert manifest.read_text() == baseline


def test_empty_directory_and_invalid_input(tmp_path: Path) -> None:
    tmp_path = tmp_path.resolve()
    notes = tmp_path / "notes"
    notes.mkdir()
    manifest = tmp_path / "baseline.json"
    run(notes, "snapshot", manifest, 2)
    doc = notes / "decision.md"
    doc.write_bytes(b"\xff")
    run(notes, "snapshot", manifest, 2)
    assert not manifest.exists()
    doc.write_text("Valid", encoding="utf-8")
    run(notes, "snapshot", notes / "in-tree.json", 2)
    run(notes, "snapshot", manifest)
    doc.unlink()
    assert json.loads(run(notes, "check", manifest, 1))["removed"] == [doc.name]
    manifest.write_text("{}", encoding="utf-8")
    run(notes, "check", manifest, 2)
    notes.rmdir()
    run(notes, "check", manifest, 2)


def test_reject_linked_directory_or_file(tmp_path: Path) -> None:
    tmp_path = tmp_path.resolve()
    notes = tmp_path / "notes"
    notes.mkdir()
    target = tmp_path / "outside.md"
    target.write_text("Outside", encoding="utf-8")
    manifest = tmp_path / "baseline.json"
    try:
        (notes / "alias.md").symlink_to(target)
    except OSError:
        pytest.skip("symlinks unavailable")
    run(notes, "snapshot", manifest, 2)
    (notes / "alias.md").unlink()
    (notes / "local.md").write_text("Valid", encoding="utf-8")
    linked_root = tmp_path / "linked"
    linked_root.symlink_to(notes, target_is_directory=True)
    run(linked_root, "snapshot", manifest, 2)
    manifest.symlink_to(target)
    run(notes, "snapshot", manifest, 2)
    assert target.read_text() == "Outside"
    manifest.unlink()
    (notes / "alias").symlink_to(tmp_path, target_is_directory=True)
    run(notes, "snapshot", manifest, 2)
    run(notes / "alias" / "notes", "snapshot", manifest, 2)
    assert not manifest.exists()
