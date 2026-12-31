"""Export exactly one standalone bundle. Requires Python 3.10+."""

import argparse
import hashlib
import os
import signal
import stat
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ("references/decisions.md", "scripts/decide.py")
# Canonical path + content digests of both published 1.4.3 layouts. No local paths.
V143 = {
    "k-engineering": "e893570997c3615d693700dd1987fa8d3b08b1d325016efb2ffbe9a5224df4c8",
    "kettu-desk": "f3acd13260781171b88b67decae8c1e45a37faabc5d7358a5816212a810cf4f2",
}
SKILLS = {
    "k-engineering": [
        "references/" + name + ".md"
        for name in ("controller", "projects", "init", "evidence")
    ] + list(CHECKER),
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


def read_bundle(dest, files):
    directories = {folder for item in files for folder in item.parents}
    for folder in sorted(directories, key=lambda path: len(path.parts)):
        current = dest / folder
        if linked(current) or not current.is_dir():
            raise ValueError("invalid output directory")
        expected = {
            item.name for item in directories | files
            if item != folder and item.parent == folder
        }
        if {child.name for child in current.iterdir()} != expected:
            raise ValueError("unexpected contents, export to a fresh directory")
    if any(linked(dest / item) or not (dest / item).is_file() for item in files):
        raise ValueError("invalid output file")
    return {item: (dest / item).read_bytes() for item in files}


def fingerprint(data):
    digest = hashlib.sha256()
    for path in sorted(data, key=lambda item: item.as_posix()):
        digest.update(path.as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(data[path].replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def previous_bundle(name, dest, files):
    try:
        return read_bundle(dest, files)
    except ValueError:
        if name in V143:
            prefix = Path("skills/k-engineering") if name == "kettu-desk" else Path()
            old = read_bundle(dest, files - {prefix / item for item in CHECKER})
            if fingerprint(old) != V143[name]:
                raise ValueError("modified previous bundle, export to a fresh directory")
            return old
        addition = {"ke-board": "scripts/trial.py", "ke-shadow": "scripts/observer.py"}
        return read_bundle(dest, files - {Path(addition[name])})


def read_source(files):
    data = {}
    for path, source in files.items():
        src = ROOT / source
        if src.resolve(strict=True) != src or not src.is_file():
            raise ValueError(f"invalid source: {source}")
        data[path] = src.read_bytes()
    return data


def verify_snapshot(files, data, folder):
    if read_bundle(folder, set(files)) != data or read_source(files) != data:
        raise ValueError("source or staged files changed during export")


@contextmanager
def recoverable_update(replacing):
    """Turn a normal POSIX termination into cancellation during a directory swap.

    Do not replace a host program's own handler or modify worker-thread signal
    policy. Hard termination still requires recovery from the sibling backup.
    """
    trap = (replacing and os.name == "posix"
            and threading.current_thread() is threading.main_thread()
            and threading.active_count() == 1
            and signal.getsignal(signal.SIGTERM) == signal.SIG_DFL)

    def cancel(signum, frame):
        raise SystemExit(128 + signum)

    try:
        if trap:
            signal.signal(signal.SIGTERM, cancel)
        yield
    finally:
        if trap and signal.getsignal(signal.SIGTERM) is cancel:
            signal.signal(signal.SIGTERM, signal.SIG_DFL)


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
    data = read_source(files)
    previous = None
    if dest.exists():
        if not update:
            raise FileExistsError(dest)
        previous = previous_bundle(name, dest, set(files))
        if previous == data:
            verify_snapshot(files, data, dest)
            return dest
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp, recoverable_update(previous is not None):
        stage = Path(tmp) / name
        for path, body in data.items():
            target = stage / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        verify_snapshot(files, data, stage)
        # Know the recovery path before the first move, even if the move is
        # interrupted immediately after the operating system completes it.
        backup = parent / f"{name}.backup-{uuid4().hex}" if previous is not None else None
        if backup is not None:
            if backup.exists() or backup.is_symlink():
                raise FileExistsError(backup)
            if read_bundle(dest, set(previous)) != previous:
                raise ValueError("output changed during export")
        try:
            if backup is not None:
                dest.rename(backup)
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(dest)
            if backup and read_bundle(backup, set(previous)) != previous:
                raise ValueError("output changed during backup")
            verify_snapshot(files, data, stage)
            stage.rename(dest)
            # Commit to the captured bytes, never to an implied live working tree.
            # Detect changes in the final move window before reporting success.
            verify_snapshot(files, data, dest)
        except BaseException:
            # Cancellation must propagate, but never silently strand the old bundle.
            if not stage.exists() and dest.is_dir() and not linked(dest):
                try:
                    installed = read_bundle(dest, set(data)) == data
                except (OSError, ValueError):
                    installed = False
                message = ("new bundle in place, recheck before reload" if installed
                           else "check destination before reload")
                print(message, dest, file=sys.stderr)
            if backup and backup.exists() and not backup.is_symlink():
                if not dest.exists() and not dest.is_symlink():
                    try:
                        backup.rename(dest)
                    except OSError as exc:
                        raise RuntimeError(f"restore failed, previous bundle at {backup}") from exc
                else:
                    print("backup", backup, file=sys.stderr)
            raise
        if backup:
            print("backup", backup)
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
