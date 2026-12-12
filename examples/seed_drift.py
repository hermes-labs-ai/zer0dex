"""Compare a quiet Markdown source directory with a local snapshot, offline."""

import argparse
import hashlib
import json
import os
import re
import stat
from pathlib import Path

FORMAT = "zer0dex-seed-sources-v1"


def _mode(path: Path) -> int:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError(f"links are unsupported: {path}")
    return info.st_mode


def _inventory(root: Path) -> dict[str, str]:
    files = {}
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            mode = _mode(path)
            if path.match("*.md"):
                if not stat.S_ISREG(mode):
                    raise ValueError(f"expected a regular Markdown file: {path}")
                data = path.read_bytes()
                # Match the seeder's UTF-8 requirement while hashing the original bytes.
                data.decode("utf-8")
                name = path.relative_to(root).as_posix()
                files[name] = hashlib.sha256(data).hexdigest()
            elif stat.S_ISDIR(mode):
                pending.append(path)
    return files


def _baseline(path: Path) -> dict[str, str]:
    if not stat.S_ISREG(_mode(path)):
        raise ValueError("expected a regular snapshot file")
    saved = json.loads(path.read_text(encoding="utf-8"))
    files = saved.get("files") if isinstance(saved, dict) else None
    if (
        not isinstance(files, dict)
        or not files
        or saved.get("format") != FORMAT
        or not all(
            isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)
            for value in files.values()
        )
    ):
        raise ValueError("invalid seed source snapshot")
    return files


def main() -> int:
    """Write a new snapshot or report drift without opening the memory store."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("snapshot", "check"))
    parser.add_argument("source", type=Path, help="one dedicated Markdown directory")
    parser.add_argument(
        "manifest", type=Path, help="private JSON file outside the source"
    )
    args = parser.parse_args()
    root, manifest = args.source, args.manifest
    try:
        for path in (root, manifest):
            for parent in reversed(path.parents):
                _mode(parent)
        if not stat.S_ISDIR(_mode(root)):
            raise ValueError("expected a source directory")
        # Compare identities to handle case aliases on case-insensitive volumes.
        parent = manifest.parent.resolve(strict=True)
        if any(root.samefile(p) for p in (parent, *parent.parents)):
            raise ValueError("keep the snapshot outside the source directory")
        current = _inventory(root)
        if args.action == "snapshot":
            if not current:
                raise ValueError("no Markdown files to snapshot")
            fd = os.open(manifest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as out:
                json.dump({"format": FORMAT, "files": current}, out, sort_keys=True)
            print(json.dumps({"recorded": len(current)}))
            return 0

        old = _baseline(manifest)
        changes = {
            "added": sorted(current.keys() - old.keys()),
            "changed": sorted(
                k for k in current.keys() & old.keys() if current[k] != old[k]
            ),
            "removed": sorted(old.keys() - current.keys()),
        }
        print(json.dumps(changes))
        return int(any(changes.values()))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
