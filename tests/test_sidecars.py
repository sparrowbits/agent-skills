"""Synthetic inputs only. Exercise standalone exports in temporary homes."""

import json
import os
import platform
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from export_skills import export

MAC = (
    platform.system() == "Darwin"
    and shutil.which("node")
    and Path("/usr/bin/sandbox-exec").exists()
)


class Standalone(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.work = self.base / "synthetic project"
        self.home = self.base / "home"
        self.out = self.base / "exports"
        self.work.mkdir()
        self.home.mkdir()
        self.board = export("ke-board", self.out) / "scripts/trial.py"
        self.shadow = export("ke-shadow", self.out) / "scripts/shadow.py"

    def call(self, script, *args, payload=None, ok=True, cwd=None):
        result = subprocess.run(
            [sys.executable, "-IB", str(script), *args],
            cwd=cwd or self.work,
            env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)),
            input=json.dumps(payload, ensure_ascii=False).encode()
            if payload is not None
            else b"",
            capture_output=True,
            check=False,
            timeout=25,
        )
        self.assertEqual(
            result.returncode, 0 if ok else 2, result.stdout + result.stderr
        )
        value = json.loads(result.stdout)
        if not ok:
            self.assertIn("skipped", value)
        return value

    def op(self, op, *args, **kwargs):
        return self.call(
            self.board,
            "--enable",
            "--project",
            str(self.work),
            op,
            payload=list(args),
            **kwargs,
        )

    def test_binding_pause_and_isolation(self):
        self.assertEqual(self.call(self.board, "bind"), "off")
        self.assertEqual(self.op("start", "A", 1, ["Q"]), "off")
        self.assertFalse(list(self.home.iterdir()))
        self.op("bind")
        other = self.base / "other"
        other.mkdir()
        self.op("status", cwd=other, ok=False)
        self.assertEqual(
            self.call(
                self.board, "--enable", "--project", str(other), "status", cwd=other
            ),
            "off",
        )
        self.op("pause")
        self.assertEqual(self.op("bind")["mode"], "暂停")
        self.op("start", "A", 1, ["Q"], ok=False)
        self.assertEqual(self.op("query", "看板")["tasks"], [])
        self.op("resume")
        self.op("start", "A", 1, ["Q"])
        self.assertFalse(list(self.work.iterdir()))

    def test_project_specific_revisions(self):
        other = self.base / "other"
        other.mkdir()

        def register(directory):
            def invoke(op, payload=None):
                return self.call(
                    self.board,
                    "--enable",
                    "--project",
                    str(directory),
                    op,
                    payload=payload,
                    cwd=directory,
                )

            invoke("bind")
            invoke("start", ["A", 1, ["N", "task"]])
            invoke("settle", ["A", 1, ["N", "task"], [["待复审", "ref"]]])
            return invoke("query", ["看板"])["tasks"][0]

        first, second = register(self.work), register(other)
        self.assertNotEqual(first["id"], second["id"])
        self.assertNotEqual(first["rev"], second["rev"])
        self.op("review", first["id"], second["rev"], "B", "proof", "pass", ok=False)

    def test_replay_and_correction(self):
        self.op("bind")
        start = ["A", 5, ["N", "initial"]]
        cost = self.op("start", *start)
        self.assertEqual(self.op("start", *start), cost)
        self.op("start", "A", 5, ["Q"], ok=False)
        self.op("settle", "A", 5, ["N", "one", "two"], [["自测通过", "r1"]], ok=False)
        self.op("settle", *start, [{"自测通过": "ok", "ref": "r1"}], ok=False)
        self.assertEqual(self.op("status"), cost)
        self.assertEqual(self.op("query", "遗漏")["tasks"][0]["title"], "initial")
        final = ["A", 5, ["N", "one", "two"], [["自测通过", "r1"], ["阻塞", "r2"]]]
        cost = self.op("settle", *final)
        self.assertEqual(self.op("settle", *final), cost)
        self.assertEqual(self.op("start", *start), cost)
        self.op("settle", "A", 5, ["Q"], [], ok=False)
        self.op("start", "B", 5, ["N", "three"])
        self.op("start", "A", 6, ["N", "duplicate"])
        self.op("settle", "A", 6, ["A", 5, 1], [["待确认", "r3"]])
        self.assertEqual(len(self.op("query", "看板")["tasks"]), 3)
        self.assertFalse(self.op("query", "阻塞")["tasks"])
        self.op("settle", "B", 5, ["Q"], [])
        self.assertEqual(len(self.op("query", "待验收")["tasks"]), 2)
        self.op("start", "B", 6, ["R", 5, 0], ok=False)
        self.op("start", "A", 7, ["N", "parent"])
        self.op("start", "A", 8, ["A", 7, 0])
        self.op("settle", "A", 7, ["Q"], [], ok=False)
        self.op("settle", "A", 8, ["Q"], [])
        cost = self.op("settle", "A", 7, ["Q"], [])
        self.assertEqual(self.op("start", "A", 8, ["A", 7, 0]), cost)

    def test_revision_bound_evidence(self):
        self.op("bind")

        def task():
            return self.op("query", "看板")["tasks"][0]

        self.op("start", "A", 1, ["N", "first"])
        self.op("settle", "A", 1, ["N", "first"], [["自测通过", "r1"]])
        t = task()
        old = [t["id"], t["rev"]]
        self.op("review", *old, "A", "review/1", "pass", ok=False)
        self.op("accept", *old, "user/A/2", ok=False)
        proof = [*old, "B", "review/1", "pass"]
        cost = self.op("review", *proof)
        self.assertEqual(cost, self.op("review", *proof))
        self.op("accept", *old, "user/A/2")
        self.assertEqual(task()["stage"], "已完成")
        self.op("start", "A", 3, ["R", 1, 0])
        self.assertNotIn("accepted", task())
        self.assertNotIn("proof", task())
        self.op("review", t["id"], task()["rev"], "B", "review/2", "pass", ok=False)
        self.op("settle", "A", 3, ["R", 1, 0], [["待复审", "r3"]])
        self.assertEqual(self.op("query", "返工")["tasks"][0]["reworks"], 1)
        self.op("accept", *old, "user/A/2", ok=False)
        self.op("review", *proof, ok=False)
        new = [t["id"], task()["rev"]]
        self.assertNotEqual(old, new)
        self.op("review", *new, "B", "r1", "pass", ok=False)
        self.op("review", *new, "B", "review/1", "pass", ok=False)
        self.op("review", *new, "B", "review/2", "pass")
        self.op("accept", *new, "user/A/1", ok=False)
        self.op("accept", *new, "user/A/2", ok=False)
        self.op("accept", *new, "user/A/4")
        self.assertFalse(self.op("query", "未完成")["tasks"])
        self.op("start", "A", 5, ["A", 1, 0])
        self.op("settle", "A", 5, ["A", 1, 0], [["待复审", "r5"]])
        self.op("review", t["id"], task()["rev"], "C", "review/3", "fail")
        self.assertEqual(task()["stage"], "需返工")
        self.op("accept", t["id"], task()["rev"], "user/A/6", ok=False)

    def test_candidates_and_cursor(self):
        self.op("bind")
        self.op("track", "A", 7)
        rows = [[8, "new"], [9, "ignore"], [10, "uncertain"]]
        self.assertEqual(self.op("sync", "A", rows), 10)
        self.assertEqual(self.op("sync", "A", rows), 10)
        self.op("sync", "A", [[8, "ignore"]], ok=False)
        self.op("sync", "A", [[11, "delivery"], [13, "new"]], ok=False)
        self.assertEqual(self.op("tracked"), [["A", 10, 97]])
        view = self.op("query", "遗漏")
        self.assertEqual(view["attention"], [["A", 10, "缺登记"]])
        (t,) = view["tasks"]
        self.assertEqual(t["source"], "历史候选")
        self.op("review", t["id"], t["rev"], "B", "review/1", "pass", ok=False)
        self.op("start", "A", 8, ["N", "confirmed"])
        self.op("settle", "A", 8, ["N", "confirmed"], [["阻塞", "r8"]])
        self.assertEqual(len(self.op("query", "阻塞")["tasks"]), 1)
        self.assertFalse(self.op("query", "遗漏")["tasks"])

    def test_caps(self):
        lib = runpy.run_path(str(self.board))
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript(lib["SCHEMA"])
        db.execute("INSERT INTO config VALUES ('test',0)")
        db.commit()
        run = lib["Board"](db).run
        run("track", ["A", 0])
        for i in range(10):
            run("sync", ["A", [[i * 10 + j, "ignore"] for j in range(1, 11)]])
        run("start", ["B", 1, ["Q"]])
        for i in range(2, 21):
            run("start", ["A", i, ["Q"]])
        with self.assertRaises(ValueError):
            run("start", ["A", 21, ["Q"]])
        run("settle", ["A", 20, ["Q"], []])
        for i in range(10):
            run("sync", ["A", [[i * 10 + j, "ignore"] for j in range(1, 11)]])
        self.assertEqual(run("status", [])["history"], 100)
        with self.assertRaises(ValueError):
            run("sync", ["A", [[101, "new"]]])
        with self.assertRaises(ValueError):
            run("sync", ["B", [[1, "new"]]])
        before = run("status", [])
        with (
            patch.dict(run.__func__.__globals__, MAX_BYTES=before["bytes"] + 1),
            self.assertRaises(ValueError),
        ):
            run("settle", ["A", 19, ["Q"], []])
        self.assertEqual(before, run("status", []))

    def test_update_previous_layout(self):
        for name, added in [
            ("ke-board", self.board),
            ("ke-shadow", self.shadow.with_name("observer.py")),
        ]:
            added.unlink()
            export(name, self.out, True)
            self.assertTrue(added.exists())
            (backup,) = self.out.glob(name + ".backup-*")
            self.assertFalse((backup / "scripts" / added.name).exists())
            (added.parent / "extra").touch()
            with self.assertRaises(ValueError):
                export(name, self.out, True)

    def test_off_and_windows(self):
        args = ["--compare", "missing.json", "absent.json"]
        self.assertEqual(self.call(self.shadow, *args), "off")
        main = runpy.run_path(str(self.shadow))["main"]
        with (
            patch("platform.system", return_value="Windows"),
            patch.object(sys, "argv", ["shadow.py", "--enable", *args]),
        ):
            self.assertIn("skipped", main())

    @unittest.skipUnless(MAC, "requires macOS sandbox and Node")
    def test_comparison(self):
        target = {"items": [1, 2], "state": {"shown": True}}
        counter = {"items": [2, 1], "state": {"shown": True}}
        values = [
            target,
            counter,
            dict(target, items=[3]),
            dict(target, state={}),
            dict(target, state={"shown": 1}),
        ]
        plan = {
            "candidate": "demo",
            "checks": {
                str(i): {"expected": target, "counterexample": counter}
                for i in range(8)
            },
        }
        obs = {str(i): {"status": "done", "value": v} for i, v in enumerate(values)}
        obs["5"] = {"status": "timeout", "value": target}
        obs["6"] = {"status": "done"}

        def compare(candidate="demo", ok=True):
            (self.work / "plan.json").write_text(json.dumps(plan), encoding="utf8")
            (self.work / "obs.json").write_text(
                json.dumps({"candidate": candidate, "observations": obs}),
                encoding="utf8",
            )
            return self.call(
                self.shadow, "--enable", "--compare", "plan.json", "obs.json", ok=ok
            )

        result = compare()
        self.assertEqual(
            result["results"],
            ["匹配", "复现", "变化", "缺证", "变化", "缺证", "缺证", "缺证"],
        )
        self.assertNotIn("items", json.dumps(result))
        self.assertFalse(result["all_matched"])
        self.assertEqual(compare("old")["results"], ["缺证"] * 8)
        obs.update({k: {"status": "done", "value": target} for k in plan["checks"]})
        self.assertTrue(compare()["all_matched"])
        (self.work / "plan.json").write_bytes(
            b'{"candidate":"d","checks":{"a":{"expected":{"n":0.1}}}}'
        )
        for literal in (b"0.10000000000000001", b"0.10", b'"0.1"', b'["0.1"]'):
            (self.work / "obs.json").write_bytes(
                b'{"candidate":"d","observations":{"a":{"status":"done","value":{"n":'
                + literal
                + b"}}}}"
            )
            strict = self.call(
                self.shadow, "--enable", "--compare", "plan.json", "obs.json"
            )
            self.assertEqual(strict["results"], ["变化"])
            self.assertFalse(strict["all_matched"])
        obs["extra"] = {"status": "done", "value": target}
        self.assertFalse(compare()["all_matched"])
        plan["checks"]["0"]["counterexample"] = target
        compare(ok=False)
        for raw in (b'{"checks":{},"checks":{}}', b'{"n":NaN}', b" " * 524289):
            (self.work / "plan.json").write_bytes(raw)
            self.call(
                self.shadow, "--enable", "--compare", "plan.json", "obs.json", ok=False
            )
        (self.work / "alias.json").symlink_to(self.work / "obs.json")
        self.call(
            self.shadow, "--enable", "--compare", "alias.json", "obs.json", ok=False
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
