"""Run with python -IB tests/test_exports.py from a checkout."""

import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from export_skills import CHECKER, COMMANDS, SKILLS, V143, export, fingerprint


class Exports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.work = self.base / "work"
        self.work.mkdir()
        self.out = self.base / "output folder"

    def call(self, script, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-IB", str(script), *args],
            cwd=self.work,
            env=dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home)),
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr + result.stdout)
        if ok:
            return json.loads(result.stdout)

    def test_bundles(self):
        for name in SKILLS:
            folder = export(name, self.out)
            text = (folder / "SKILL.md").read_text(encoding="utf8")
            self.assertTrue(text.startswith(f"---\nname: {name}\ndescription: "))
            for doc in folder.rglob("*.md"):
                for link in re.findall(
                    r"\]\(([^)]+)\)", doc.read_text(encoding="utf8")
                ):
                    dest = (doc.parent / link).resolve()
                    self.assertTrue(dest.is_relative_to(folder) and dest.is_file())
        plugin = export("kettu-desk", self.out)
        meta = json.loads((plugin / "plugin.json").read_bytes())
        self.assertEqual((meta["name"], meta["version"]), ("kettu-desk", "1.5.0"))
        self.assertEqual(meta["extensions"], {"sh.kettu": {"format": 1}})
        source = ROOT / "skills/k-engineering"
        bundled = plugin / "skills/k-engineering"
        for path in (source / "SKILL.md", *(source / "references").glob("*.md"),
                     *(source / "scripts").glob("*.py")):
            self.assertEqual(
                (bundled / path.relative_to(source)).read_bytes(), path.read_bytes()
            )
        commands = list((plugin / "sh.kettu/commands").glob("*.md"))
        self.assertEqual({p.stem for p in commands}, {"k-" + name for name in COMMANDS})
        self.assertEqual(len(commands), 8)
        for command in commands:
            original = ROOT / "integrations/kettu/sh.kettu/commands" / command.name
            self.assertEqual(command.read_bytes(), original.read_bytes())
            self.assertIn("{{scope}}", command.read_text(encoding="utf8"))
        self.assertEqual(len([p for p in plugin.rglob("*") if p.is_file()]), 16)
        self.assertEqual(
            [p.name for p in (plugin / "skills").iterdir()], ["k-engineering"]
        )

    def test_closeout_rules(self):
        # Text fallback for hosts without Python. test_decisions exercises the actual policy.
        skill = export("k-engineering", self.out)
        entry = (skill / "SKILL.md").read_text(encoding="utf8")
        self.assertRegex(entry, r"同批.*自动归档.*\(references/controller\.md\)")
        for phrase in (
            "已获准派单且用户允许归档普通子会话",
            "下一批派发前",
            "本轮结束前",
            "只读命令或仅加载技能不产生授权",
        ):
            self.assertIn(phrase, entry)
        doc = (skill / "references/controller.md").read_text(encoding="utf8")
        section = doc.split("## 普通子会话自动归档", 1)[1].split("\n## ", 1)[0]
        before, action, after = section.partition("`archive_session`")
        self.assertTrue(action)
        for phrase in (
            "parent_id` 等于本总控编号",
            "started_by_you=true",
            "host",
            "id",
            "agent",
            "read_session_history",
            "next_reply_offset",
            "工作流和机器人",
            "证据索引",
            "整改",
            "archived=false",
            "pinned=false",
            "必核信息缺失",
            "遗留写权",
            "待审批",
            "running_work",
            "waiting_requests",
            "手动接管",
            "未经用户确认不得归档",
            "归档前立即",
            "get_session",
        ):
            self.assertIn(phrase, before)
        self.assertIn("运行中跳过", entry)
        self.assertNotIn("不因后续空闲自动放行", before)
        self.assertNotIn("缺失字段不能当作否定值", before)
        self.assertNotIn("核实 `running_work` 为空、`waiting_requests` 为零", before)
        self.assertIn("省略不能推定为空", before)
        self.assertIn("本次终态通知、完整结果、最新轮次、工具和交接记录", before)
        for condition, outcome in (
            ("正常运行后收到终态回报", "不算异动"),
            ("`pinned` 省略", "保留"),
            ("`permission` 省略", "有效 `mode` 及实际沙箱边界核实权限"),
            ("`running_work` 非空", "任一项即保留"),
            ("`waiting_requests` 大于零", "任一项即保留"),
            ("可选提示省略一项或两项", "证据齐全且全部条件满足时才可逐项归档"),
            ("佐证不足", "一律保留"),
        ):
            with self.subTest(condition=condition):
                self.assertRegex(
                    before, re.escape(condition) + r"[^。]*" + re.escape(outcome)
                )
        self.assertIn("get_session", after)
        self.assertIn("archived=true", after)
        self.assertIn("after_turn", after)
        self.assertIn("重复回调或已归档只核结果", section)
        self.assertIn("`after_turn` 或不明留待下个自然检查点回读", after)
        self.assertIn("`archived=true` 且结果可追溯", after)
        self.assertIn("禁止为收纳停止或删除会话", section)
        self.assertIn("禁止批量归档", section)
        self.assertIn("自动归档一律禁止使用 `replaces`。", section)

    def test_update(self):
        dest = export("kettu-desk", self.out)
        with self.assertRaises(FileExistsError):
            export("kettu-desk", self.out)
        export("kettu-desk", self.out, True)
        self.assertEqual(list(self.out.iterdir()), [dest])
        (dest / "plugin.json").write_bytes(b"old")
        export("kettu-desk", self.out, True)
        (backup,) = self.out.glob("*.backup-*")
        self.assertEqual((backup / "plugin.json").read_bytes(), b"old")
        empty = dest / "skills" / "empty"
        empty.mkdir()
        with self.assertRaises(ValueError):
            export("kettu-desk", self.out, True)
        empty.rmdir()
        (dest / "extra").touch()
        with self.assertRaises(ValueError):
            export("kettu-desk", self.out, True)
        self.assertTrue((dest / "extra").exists())

    def test_only_matching_old_layout_migrates(self):
        for name in ("k-engineering", "kettu-desk"):
            dest = export(name, self.out)
            skill = dest if name == "k-engineering" else dest / "skills" / "k-engineering"
            for rel in CHECKER:
                (skill / rel).unlink()
            (skill / "scripts").rmdir()
            # Synthetic fixture. The release check also replays actual 1.4.3.
            files = {p.relative_to(dest): p.read_bytes() for p in dest.rglob("*") if p.is_file()}
            digest = fingerprint(files)
            with patch.dict(V143, {name: digest}):
                target = skill / "SKILL.md"
                before = target.read_bytes()
                target.write_bytes(before + b"custom")
                with self.assertRaises(ValueError):
                    export(name, self.out, True)
                self.assertEqual(target.read_bytes(), before + b"custom")
                self.assertFalse(list(self.out.glob(name + ".backup-*")))
                target.write_bytes(before)
                export(name, self.out, True)
                (backup,) = self.out.glob(name + ".backup-*")
                old = {p.relative_to(backup): p.read_bytes() for p in backup.rglob("*") if p.is_file()}
                self.assertEqual(old, files)
                self.assertTrue((skill / "scripts/decide.py").is_file())
                self.assertEqual(export(name, self.out, True), dest)
                self.assertEqual(list(self.out.glob(name + ".backup-*")), [backup])

    def test_changed_while_staging_and_failed_swap(self):
        dest = export("kettu-desk", self.out)
        target = dest / "plugin.json"
        target.write_bytes(b"previous")
        original = Path.rename

        def changed(path, destination):
            if path == dest:
                target.write_bytes(b"edited during staging")
            return original(path, destination)

        with patch.object(Path, "rename", changed), self.assertRaises(ValueError):
            export("kettu-desk", self.out, True)
        self.assertEqual(target.read_bytes(), b"edited during staging")

        def refused(path, destination):
            if destination == dest and path.name == dest.name:
                raise OSError("synthetic swap failure")
            return original(path, destination)

        with patch.object(Path, "rename", refused), self.assertRaises(OSError):
            export("kettu-desk", self.out, True)
        self.assertEqual(target.read_bytes(), b"edited during staging")
        self.assertEqual(list(self.out.iterdir()), [dest])

    def test_cancel_between_backup_and_activation_restores_original(self):
        dest = export("kettu-desk", self.out)
        marker = dest / "plugin.json"
        marker.write_bytes(b"previous")
        original = Path.rename
        for phase in ("after_backup", "before_activate"):
            def cancel(path, destination):
                if phase == "before_activate" and path.name == dest.name and destination == dest:
                    raise KeyboardInterrupt()
                moved = original(path, destination)
                if phase == "after_backup" and path == dest:
                    raise KeyboardInterrupt()
                return moved
            with patch.object(Path, "rename", cancel), self.assertRaises(KeyboardInterrupt):
                export("kettu-desk", self.out, True)
            self.assertEqual(marker.read_bytes(), b"previous")
            self.assertEqual(list(self.out.iterdir()), [dest])

    def test_source_switch_cannot_mix_versions(self):
        # Only edit a disposable clone of the source. Keep the installed copy untouched.
        repo = self.work / "repo"
        relative = Path("skills/k-engineering")
        folder = repo / relative
        shutil.copytree(ROOT / relative, folder)
        entry, helper = folder / "SKILL.md", folder / "scripts/decide.py"
        for path in (entry, helper):
            path.chmod(0o600)
        with patch.dict(export.__globals__, ROOT=repo):
            dest = export("k-engineering", self.out)
            original = Path.read_bytes
            old = {p: p.read_bytes() for p in dest.rglob("*") if p.is_file()}
            version_a = original(entry)
            entry.write_bytes(version_a + b"\nA\n")

            def switch(src):
                body = original(src)
                if src == entry and body == version_a + b"\nA\n":
                    entry.write_bytes(version_a + b"\nB\n")
                    helper.write_bytes(original(helper) + b"\n# version B\n")
                return body

            with patch.object(Path, "read_bytes", switch), self.assertRaises(ValueError):
                export("k-engineering", self.out, True)
            self.assertEqual({p: p.read_bytes() for p in dest.rglob("*") if p.is_file()}, old)
            self.assertEqual(list(self.out.iterdir()), [dest])

    def test_interrupted_after_swap_reports_new_state(self):
        dest = export("kettu-desk", self.out)
        old = dest / "plugin.json"
        final = old.read_bytes()
        old.write_bytes(b"previous")
        original = Path.rename

        def cancel(path, destination):
            moved = original(path, destination)
            if path.name == dest.name and destination == dest:
                raise KeyboardInterrupt()
            return moved

        messages = StringIO()
        with redirect_stderr(messages), patch.object(Path, "rename", cancel), self.assertRaises(KeyboardInterrupt):
            export("kettu-desk", self.out, True)
        (backup,) = self.out.glob("kettu-desk.backup-*")
        self.assertIn("new bundle in place", messages.getvalue())
        self.assertIn(str(backup), messages.getvalue())
        self.assertEqual(old.read_bytes(), final)
        self.assertEqual((backup / "plugin.json").read_bytes(), b"previous")

    def test_source_changes_during_final_move_are_not_reported_as_success(self):
        repo = self.work / "repo"
        folder = repo / "skills/k-engineering"
        shutil.copytree(ROOT / "skills/k-engineering", folder)
        entry = folder / "SKILL.md"
        with patch.dict(export.__globals__, ROOT=repo):
            dest = export("k-engineering", self.out)
            before = entry.read_bytes()
            entry.chmod(0o600)
            entry.write_bytes(before + b"\nversion-A\n")
            rename = Path.rename

            def edit_at_activation(path, destination):
                if destination == dest and path.name == dest.name:
                    entry.write_bytes(before + b"\nversion-B\n")
                return rename(path, destination)

            log = StringIO()
            with (patch.object(Path, "rename", edit_at_activation), redirect_stderr(log),
                  self.assertRaises(ValueError)):
                export("k-engineering", self.out, True)
            (backup,) = self.out.glob("k-engineering.backup-*")
            self.assertIn(str(backup), log.getvalue())
            self.assertEqual((backup / "SKILL.md").read_bytes(), before)
            self.assertEqual((dest / "SKILL.md").read_bytes(), before + b"\nversion-A\n")

    @unittest.skipUnless(os.name == "posix", "tests a catchable POSIX termination")
    def test_termination_between_moves_restores_export(self):
        dest = export("kettu-desk", self.out)
        marker = dest / "plugin.json"
        marker.write_bytes(b"previous")
        # Confine the signal to a fresh child, never the test runner or a user process.
        body = """
import runpy, signal, sys
from pathlib import Path
from unittest.mock import patch
export = runpy.run_path(sys.argv[1])["export"]
parent = Path(sys.argv[2])
target = parent / "kettu-desk"
rename = Path.rename
def interrupted(src, dst):
    result = rename(src, dst)
    if src == target:
        signal.raise_signal(signal.SIGTERM)
    return result
signal.signal(signal.SIGTERM, signal.SIG_DFL)
with patch.object(Path, "rename", interrupted):
    try:
        export("kettu-desk", parent, True)
    finally:
        if signal.getsignal(signal.SIGTERM) != signal.SIG_DFL:
            raise RuntimeError("signal handler leaked")
"""
        proc = subprocess.run([sys.executable, "-IB", "-c", body,
                               str(ROOT / "tools/export_skills.py"), str(self.out)],
                              cwd=self.work, timeout=15, capture_output=True)
        self.assertEqual(proc.returncode, 128 + signal.SIGTERM, proc.stderr)
        self.assertEqual(marker.read_bytes(), b"previous")
        self.assertEqual(list(self.out.iterdir()), [dest])

    def test_board(self):
        script = export("ke-board", self.out) / "scripts/board.py"
        self.assertEqual(self.call(script, "list"), "off")
        self.assertFalse((self.home / ".ke-board-local").exists())

        def board(*args, **kwargs):
            return self.call(script, "--enable", *args, **kwargs)

        board("start", "T1")
        self.assertEqual(board("start", "T1"), "unchanged")
        board("tested", "T1", "--ref", "E1")
        board("accepted", "T1", "--ref", "E2", ok=False)
        board("reviewed", "T1", "--ref", "E2")
        board("accepted", "T1", "--ref", "E2", ok=False)
        board("accepted", "T1", "--ref", "E3")
        board("rework", "T1")
        self.assertEqual(len(board("history", "T1")), 5)
        self.assertEqual(board("list")[0][1], "rework")
        self.assertFalse(list(self.work.iterdir()))

    def test_skip(self):
        script = export("ke-shadow", self.out) / "scripts/shadow.py"
        self.assertEqual(self.call(script, "--probe"), "off")
        import runpy

        main = runpy.run_path(str(script))["main"]
        with (
            patch("platform.system", return_value="Windows"),
            patch.object(sys, "argv", ["shadow.py", "--enable", "--probe"]),
        ):
            self.assertIn("skipped", main())

    @unittest.skipUnless(
        platform.system() == "Darwin"
        and shutil.which("node")
        and Path("/usr/bin/sandbox-exec").exists(),
        "requires macOS sandbox and Node",
    )
    def test_isolation(self):
        script = export("ke-shadow", self.out) / "scripts/shadow.py"
        (self.work / "ok.mjs").write_bytes(b'throw Error("never run");')
        (self.work / "bad.mjs").write_bytes(b"const =")
        results = self.call(script, "--enable", "ok.mjs", "bad.mjs")
        self.assertEqual([r["status"] for r in results], ["parsed", "needs review"])
        (self.work / "link.mjs").symlink_to(self.work / "ok.mjs")
        self.call(script, "--enable", "link.mjs", ok=False)
        self.call(script, "--enable", "../work/ok.mjs", ok=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
