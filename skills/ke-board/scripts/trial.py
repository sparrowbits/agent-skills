"""Local turn ledger derived from the 0.4 board. No session or network access."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

LIMIT = 20
MAX_HISTORY = 100
MAX_BYTES = 32768
STATES = ("已报告交付", "自测通过", "待确认", "阻塞", "中断", "需返工", "待复审")
SCHEMA = """
CREATE TABLE IF NOT EXISTS config(binding TEXT PRIMARY KEY,paused INTEGER);
CREATE TABLE IF NOT EXISTS starts(s TEXT PRIMARY KEY,base INTEGER);
CREATE TABLE IF NOT EXISTS notes(s TEXT,n INTEGER,original TEXT,body TEXT,receipts TEXT,PRIMARY KEY(s,n));
CREATE TABLE IF NOT EXISTS inbox(s TEXT,n INTEGER,kind TEXT,PRIMARY KEY(s,n));
CREATE TABLE IF NOT EXISTS proofs(tid TEXT,rev TEXT,issuer TEXT,ref TEXT UNIQUE,
  verdict TEXT,PRIMARY KEY(tid,rev));
CREATE TABLE IF NOT EXISTS accepted(tid TEXT,rev TEXT,ref TEXT UNIQUE,PRIMARY KEY(tid,rev));
CREATE TABLE IF NOT EXISTS budget(key TEXT PRIMARY KEY,size INTEGER);
"""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def session(s):
    require(isinstance(s, str) and re.fullmatch("[a-zA-Z0-9_-]{1,96}", s), "session")


def reference(ref):
    require(
        isinstance(ref, str)
        and re.fullmatch("[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+){0,3}", ref)
        and len(ref) <= 128,
        "reference",
    )


def number(n):
    require(type(n) is int and 1 <= n <= 2**31 - 1, "turn")


class Board:
    def __init__(self, db):
        self.d = db

    def one(self, sql, *args):
        row = self.d.execute(sql, args).fetchone()
        return row[0] if row else None

    def status(self):
        paused = self.one("SELECT paused FROM config")
        count = self.one("SELECT count(*) FROM notes")
        history = self.one("SELECT count(*) FROM inbox")
        used = self.one("SELECT coalesce(sum(size),0) FROM budget")
        mode = (
            "暂停"
            if paused
            else "字节上限"
            if used >= MAX_BYTES
            else "登记上限"
            if count >= LIMIT
            else "回采上限"
            if history >= MAX_HISTORY
            else "试用"
        )
        return {"mode": mode, "turns": count, "history": history, "bytes": used}

    def charge(self, op, args):
        raw = encode([op, *args]).encode()
        require(len(raw) <= 1024, "oversize")
        key = digest([op, *args])
        if self.d.execute(
            "INSERT OR IGNORE INTO budget VALUES(?,?)", (key, len(raw))
        ).rowcount:
            require(self.status()["bytes"] <= MAX_BYTES, "byte budget")

    def base(self, s):
        session(s)
        base = self.one("SELECT base FROM starts WHERE s=?", s)
        require(base is not None, "untracked")
        return base

    def track(self, s, n):
        session(s)
        require(type(n) is int and 0 <= n < 2**31 - 1, "base")
        if self.one("SELECT base FROM starts WHERE s=?", s) is None:
            require(
                self.one("SELECT count(*) FROM starts") < LIMIT,
                "limit",
            )
            self.d.execute("INSERT INTO starts VALUES(?,?)", (s, n))
        require(self.base(s) == n, "base conflict")

    def cursor(self, s):
        return self.one("SELECT max(n) FROM inbox WHERE s=?", s) or self.base(s)

    def capture(self, s, rows):
        base = self.base(s)
        require(isinstance(rows, list) and 1 <= len(rows) <= 10, "page size")
        previous = None
        for row in rows:
            require(isinstance(row, list) and len(row) == 2, "history pair")
            n, kind = row
            number(n)
            require(
                kind in ("new", "delivery", "uncertain", "ignore"), "history category"
            )
            require(
                base < n <= base + MAX_HISTORY
                and (previous is None or n == previous + 1),
                "gap",
            )
            previous = n
            old = self.one("SELECT kind FROM inbox WHERE s=? AND n=?", s, n)
            if old is not None:
                require(old == kind, "changed source")
                continue
            require(n == self.cursor(s) + 1, "gap")
            require(self.status()["history"] < MAX_HISTORY, "history limit")
            self.d.execute("INSERT INTO inbox VALUES(?,?,?)", (s, n, kind))
        return self.cursor(s)

    def validate(self, s, n, m):
        session(s)
        number(n)
        require(isinstance(m, list) and m, "mark")
        kind, *args = m
        if kind == "N":
            require(
                1 <= len(args) <= 8
                and all(
                    isinstance(a, str) and 0 < len(a.strip()) <= 48 and a.isprintable()
                    for a in args
                ),
                "titles",
            )
        elif kind in ("A", "R"):
            require(
                len(args) == 2
                and all(type(a) is int for a in args)
                and 0 < args[0] < n
                and args[1] >= 0,
                "target",
            )
            parent = json.loads(
                self.one("SELECT body FROM notes WHERE s=? AND n=?", s, args[0]) or "[]"
            )
            require(
                parent and parent[0] == "N" and args[1] < len(parent) - 1, "bad target"
            )
        else:
            require(kind in ("Q", "X") and not args, "type")

    def start(self, s, n, m):
        session(s)
        number(n)
        old = self.one("SELECT original FROM notes WHERE s=? AND n=?", s, n)
        if old is not None:
            require(old == encode(m), "conflicting registration")
            return
        self.validate(s, n, m)
        if self.one("SELECT base FROM starts WHERE s=?", s) is None:
            self.track(s, n - 1)
        require(self.base(s) < n <= self.base(s) + MAX_HISTORY, "outside window")
        require(self.status()["turns"] < LIMIT, "limit")
        self.d.execute(
            "INSERT INTO notes VALUES(?,?,?,?,NULL)", (s, n, encode(m), encode(m))
        )

    def settle(self, s, n, m, receipts):
        self.validate(s, n, m)
        row = self.d.execute(
            "SELECT body,receipts FROM notes WHERE s=? AND n=?", (s, n)
        ).fetchone()
        require(row, "start first")
        if row[1] is not None:
            require(tuple(row) == (encode(m), encode(receipts)), "already settled")
            return
        if row[0] != encode(m):
            for (body,) in self.d.execute(
                "SELECT body FROM notes WHERE s=? AND n>?", (s, n)
            ):
                later = json.loads(body)
                require(not (later[0] in ("A", "R") and later[1] == n), "referenced")
        count = len(m) - 1 if m[0] == "N" else int(m[0] in ("A", "R"))
        require(isinstance(receipts, list) and len(receipts) == count, "receipt count")
        for pair in receipts:
            require(isinstance(pair, list) and len(pair) == 2, "receipt pair")
            state, ref = pair
            require(state in STATES, "state")
            reference(ref)
            require(
                not self.one("SELECT 1 FROM proofs WHERE ref=?", ref)
                and not self.one("SELECT 1 FROM accepted WHERE ref=?", ref),
                "used reference",
            )
        self.d.execute(
            "UPDATE notes SET body=?,receipts=? WHERE s=? AND n=?",
            (encode(m), encode(receipts), s, n),
        )

    def project(self):
        binding = self.one("SELECT binding FROM config")
        records = {(s, n): kind for s, n, kind in self.d.execute("SELECT * FROM inbox")}
        marks = {
            (s, n): (json.loads(body), json.loads(receipts) if receipts else None)
            for s, n, body, receipts in self.d.execute(
                "SELECT s,n,body,receipts FROM notes"
            )
        }
        tasks, issues = {}, []
        for s, n in sorted(records.keys() | marks.keys()):
            m, receipts = marks.get((s, n), (None, None))
            if not m:
                action = records[s, n]
                if action == "ignore":
                    continue
                if action == "uncertain":
                    issues.append([s, n, "缺登记"])
                    continue
                m = ["N", f"历史候选 · 第 {n} 轮"]
                source = "历史候选"
            else:
                source = "主动"
                if receipts is None:
                    issues.append([s, n, "未收尾"])
            if m[0] in ("Q", "X"):
                continue
            if m[0] == "N":
                for j, title in enumerate(m[1:]):
                    tid = digest([binding, s, n, j])[:16]
                    tasks[tid] = {
                        "id": tid,
                        "title": title,
                        "origin": [s, n],
                        "index": j,
                        "source": source,
                        "stage": "待核对" if source == "历史候选" else "未收尾",
                        "rev": digest(
                            [binding, s, n, j, title, receipts[j] if receipts else None]
                        ),
                        "last": n,
                        "reworks": 0,
                        "open": receipts is None,
                    }
                    if receipts:
                        tasks[tid].update(stage=receipts[j][0], receipt=receipts[j][1])
            else:
                tid = digest([binding, s, m[1], m[2]])[:16]
                t = tasks[tid]
                t.pop("receipt", None)
                t.update(
                    last=n,
                    rev=digest([t["rev"], n, m, receipts]),
                    open=t["open"] or receipts is None,
                    stage="需返工" if m[0] == "R" else "未收尾",
                )
                t["reworks"] += int(m[0] == "R")
                if receipts:
                    t.update(stage=receipts[0][0], receipt=receipts[0][1])
        for t in tasks.values():
            key = (t["id"], t["rev"])
            proof = self.d.execute(
                "SELECT issuer,ref,verdict FROM proofs WHERE tid=? AND rev=?", key
            ).fetchone()
            if proof and not t["open"]:
                t["proof"] = dict(proof)
                t["stage"] = "需返工" if proof["verdict"] == "fail" else "复审记录通过"
                ref = self.one("SELECT ref FROM accepted WHERE tid=? AND rev=?", *key)
                if ref and proof["verdict"] == "pass":
                    t.update(stage="已完成", accepted=ref)
        return tasks, issues

    def current(self, tid, rev):
        t = self.project()[0].get(tid)
        require(
            t
            and t["source"] == "主动"
            and t["rev"] == rev
            and "receipt" in t
            and not t["open"],
            "invalid revision",
        )
        return t

    def receipt_used(self, ref):
        return any(
            ref == stored
            for (raw,) in self.d.execute(
                "SELECT receipts FROM notes WHERE receipts IS NOT NULL"
            )
            for _, stored in json.loads(raw)
        )

    def review(self, tid, rev, issuer, ref, verdict):
        t = self.current(tid, rev)
        session(issuer)
        reference(ref)
        require(
            issuer != t["origin"][0]
            and not self.receipt_used(ref)
            and verdict in ("pass", "fail"),
            "invalid proof",
        )
        require(
            t["stage"] not in ("中断", "阻塞", "需返工") or t.get("proof"), "not ready"
        )
        require(
            not self.one("SELECT 1 FROM accepted WHERE ref=?", ref), "used reference"
        )
        if "proof" in t:
            require(
                t["proof"] == {"issuer": issuer, "ref": ref, "verdict": verdict},
                "proof conflict",
            )
            return
        self.d.execute(
            "INSERT INTO proofs VALUES(?,?,?,?,?)", (tid, rev, issuer, ref, verdict)
        )

    def accept(self, tid, rev, ref):
        t = self.current(tid, rev)
        reference(ref)
        require(
            t["stage"] in ("复审记录通过", "已完成")
            and re.fullmatch(r"user/[a-zA-Z0-9_-]+/[1-9][0-9]*", ref)
            and not self.receipt_used(ref)
            and not self.one("SELECT 1 FROM proofs WHERE ref=?", ref),
            "confirmation required",
        )
        _, owner, turn = ref.split("/")
        session(owner)
        number(int(turn))
        require(owner != t["origin"][0] or int(turn) >= t["last"], "stale confirmation")
        if "accepted" in t:
            require(t["accepted"] == ref, "confirmation conflict")
            return
        self.d.execute("INSERT INTO accepted VALUES(?,?,?)", (tid, rev, ref))

    def ask(self, q):
        tasks, issues = self.project()
        rows = list(tasks.values())
        if q == "遗漏":
            rows = [x for x in rows if x["source"] == "历史候选" or x["open"]]
        elif q == "返工":
            rows = [x for x in rows if x["stage"] == "需返工" or x["reworks"]]
        elif q == "待验收":
            rows = [
                x
                for x in rows
                if x["stage"]
                in ("已报告交付", "自测通过", "待确认", "待复审", "复审记录通过")
            ]
        elif q == "阻塞":
            rows = [x for x in rows if x["stage"] in ("中断", "阻塞")]
        elif q == "未完成":
            rows = [x for x in rows if x["stage"] != "已完成"]
        else:
            require(q == "看板", "unsupported query")
        return {"tasks": rows, "attention": issues, "status": self.status()}

    def run(self, op, args):
        with self.d:
            self.d.execute("BEGIN IMMEDIATE")
            if op == "status":
                return self.status()
            if op == "query":
                return self.ask(*args)
            if op in ("pause", "resume"):
                self.d.execute("UPDATE config SET paused=?", (int(op == "pause"),))
                return self.status()
            require(not self.one("SELECT paused FROM config"), "paused")
            if op == "tracked":
                return [
                    [s, self.cursor(s), MAX_HISTORY - self.status()["history"]]
                    for (s,) in self.d.execute("SELECT s FROM starts ORDER BY s")
                ]
            if op == "sync":
                return self.capture(*args)
            self.charge(op, args)
            actions = {
                "track": self.track,
                "start": self.start,
                "settle": self.settle,
                "review": self.review,
                "accept": self.accept,
            }
            require(op in actions, "operation")
            actions[op](*args)
            return self.status()


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--enable", action="store_true")
    parser.add_argument("--project", type=Path)
    parser.add_argument(
        "operation",
        choices=(
            "bind",
            "status",
            "pause",
            "resume",
            "tracked",
            "track",
            "start",
            "settle",
            "review",
            "accept",
            "sync",
            "query",
        ),
    )
    options = parser.parse_args()
    if not options.enable:
        return "off"
    root = Path.cwd().resolve()
    require(
        options.project and options.project.resolve(strict=True) == root,
        "wrong project",
    )
    home = Path.home().resolve() / ".ke-board-local"
    key = digest(os.path.normcase(str(root)))
    path = home / ("turns-" + key + ".sqlite")
    require(
        home.resolve() == home
        and not home.is_relative_to(root)
        and not root.is_relative_to(home)
        and not path.is_symlink(),
        "unsafe state location",
    )
    op = options.operation
    if op != "bind" and not path.is_file():
        return "off"
    if op == "bind":
        home.mkdir(mode=0o700, exist_ok=True)
    if os.name == "posix":
        info = home.stat()
        require(
            info.st_uid == os.getuid() and not info.st_mode & 0o077,
            "private directory required",
        )
    db = sqlite3.connect(path, timeout=0.25)
    db.row_factory = sqlite3.Row
    try:
        if op == "bind":
            db.executescript(SCHEMA)
            with db:
                db.execute(
                    "INSERT INTO config SELECT ?,0 WHERE NOT EXISTS (SELECT 1 FROM config)",
                    (key,),
                )
        board = Board(db)
        require(board.one("SELECT binding FROM config") == key, "binding mismatch")
        if op == "bind":
            return board.status()
        args = []
        if op not in ("status", "pause", "resume", "tracked"):
            raw = sys.stdin.buffer.read(1025)
            require(len(raw) <= 1024, "oversize")
            args = json.loads(raw.decode("utf8"))
            require(isinstance(args, list), "expected array")
        return board.run(op, args)
    finally:
        db.close()


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=True))
    except (
        ValueError,
        TypeError,
        OverflowError,
        RecursionError,
        OSError,
        sqlite3.Error,
    ) as error:
        print(json.dumps({"skipped": type(error).__name__}))
        sys.exit(2)
