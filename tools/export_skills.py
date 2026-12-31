"""Export exactly one standalone bundle. Requires Python 3.10+."""

import argparse
import stat
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {
    "k-engineering": [
        "references/" + name + ".md"
        for name in ("controller", "projects", "init", "evidence")
    ],
    "ke-board": ["scripts/board.py", "scripts/trial.py"],
    "ke-shadow": [
        "scripts/shadow.py",
        "scripts/sandbox.py",
        "scripts/isolation.cjs",
        "scripts/observer.py",
    ],
}
COMMANDS = ("dev", "focus", "handoff", "improve", "init", "report", "verify", "visual")


def manifest(name):
    plugin = name == "kettu-desk"
    skill = "k-engineering" if plugin else name
    base = Path("skills") / skill
    files = {}
    for item in ["SKILL.md", *SKILLS[skill]]:
        files[base / item if plugin else Path(item)] = base / item
    if plugin:
        for item in ["plugin.json", *(f"sh.kettu/commands/k-{c}.md" for c in COMMANDS)]:
            files[Path(item)] = Path("integrations/kettu") / item
    return files


def linked(path):
    if path.is_symlink():
        return True
    attrs = getattr(path.lstat(), "st_file_attributes", 0)
    return bool(attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def export(name, parent, update=False):
    parent = Path(parent).expanduser().resolve()
    dest = parent / name
    if (
        dest.is_relative_to(ROOT)
        or ROOT.is_relative_to(dest)
        or dest.is_symlink()
        or (dest.exists() and linked(dest))
    ):
        raise ValueError("choose a separate output directory")
    files = manifest(name)
    data = {}
    for path, source in files.items():
        src = ROOT / source
        if src.resolve(strict=True) != src or not src.is_file():
            raise ValueError(f"invalid source: {source}")
        data[path] = src.read_bytes()
    if dest.exists():
        if not update:
            raise FileExistsError(dest)
        # Only the two known previous standalone layouts may omit a file.
        existing = set(files)
        added = {"ke-board": "scripts/trial.py", "ke-shadow": "scripts/observer.py"}
        if name in added:
            extra = dest / added[name]
            if not extra.exists() and not extra.is_symlink():
                existing.remove(Path(added[name]))
        directories = {folder for item in existing for folder in item.parents}
        for folder in sorted(directories, key=lambda path: len(path.parts)):
            current = dest / folder
            if linked(current) or not current.is_dir():
                raise ValueError("invalid output directory")
            expected = {
                item.name
                for item in directories | existing
                if item != folder and item.parent == folder
            }
            if {child.name for child in current.iterdir()} != expected:
                raise ValueError("unexpected contents, export to a fresh directory")
        if any(linked(dest / item) or not (dest / item).is_file() for item in existing):
            raise ValueError("invalid output file")
        if existing == set(files) and all(
            (dest / path).read_bytes() == body for path, body in data.items()
        ):
            return dest
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / name
        for path, body in data.items():
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        backup = None
        if dest.exists():
            if not update:
                raise FileExistsError(dest)
            backup = dest.rename(parent / f"{name}.backup-{uuid4().hex}")
            print("backup", backup)
        try:
            stage.rename(dest)
        except OSError:
            if backup and not dest.exists():
                backup.rename(dest)
            raise
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False, description=__doc__)
    parser.add_argument("name", choices=["kettu-desk", *SKILLS])
    parser.add_argument("parent", help="parent folder outside the repository")
    parser.add_argument(
        "--update", action="store_true", help="keep previous bundle beside export"
    )
    args = parser.parse_args()
    print(export(args.name, args.parent, args.update))
