"""Local, opt-in event ledger. Only opaque references are stored."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path

STATES = ("start", "blocked", "pending", "tested", "reviewed", "accepted", "rework")


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", value):
        raise argparse.ArgumentTypeError("expected a short identifier")
    return value


def record(db, action, task, ref):
    db.execute("BEGIN IMMEDIATE")
    db.execute(
        "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, "
        "task TEXT, state TEXT, ref TEXT, stamp TEXT DEFAULT CURRENT_TIMESTAMP)"
    )
    if action == "list":
        return db.execute(
            "SELECT task, state, ref, stamp FROM events WHERE id IN "
            "(SELECT max(id) FROM events GROUP BY task) ORDER BY task"
        ).fetchall()
    if not task:
        raise ValueError("missing task")
    if action == "history":
        return db.execute(
            "SELECT state, ref, stamp FROM events WHERE task=? ORDER BY id", (task,)
        ).fetchall()
    last = db.execute(
        "SELECT state, ref FROM events WHERE task=? ORDER BY id DESC LIMIT 1", (task,)
    ).fetchone()
    if last == (action, ref):
        return "unchanged"
    if (last is None) != (action == "start"):
        raise ValueError("check task id or start first")
    if last and last[0] == "accepted" and action != "rework":
        raise ValueError("reopen with rework")
    if action in ("tested", "reviewed", "accepted") and not ref:
        raise ValueError("evidence required")
    if action == "accepted" and (last[0] != "reviewed" or ref == last[1]):
        raise ValueError("review and separate acceptance required")
    db.execute("INSERT INTO events(task,state,ref) VALUES(?,?,?)", (task, action, ref))
    return action


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--enable", action="store_true")
    parser.add_argument("action", choices=(*STATES, "history", "list"))
    parser.add_argument("task", nargs="?", type=identifier)
    parser.add_argument("--ref", type=identifier)
    args = parser.parse_args()
    if not args.enable:
        return "off"
    root = Path.cwd().resolve()
    home = Path.home().resolve() / ".ke-board-local"
    key = hashlib.sha256(str(root).encode()).hexdigest()
    path = home / (key + ".sqlite")
    if home.resolve() != home or home.is_relative_to(root) or path.is_symlink():
        raise ValueError("unsafe state location")
    home.mkdir(mode=0o700, exist_ok=True)
    if os.name == "posix":
        info = home.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("require private state directory")
    db = sqlite3.connect(path, timeout=0.25)
    try:
        with db:
            return record(db, args.action, args.task, args.ref)
    finally:
        db.close()


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except (OSError, ValueError, sqlite3.Error) as error:
        raise SystemExit(f"skipped: {error}")
