"""Exercise the exported read-only checker with synthetic observations only."""
import copy
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORT = runpy.run_path(str(ROOT / "tools/export_skills.py"))["export"]
SCOPE = "host/project/module/ticket"
CHECKS = ("board", "sessions", "workflow", "tree", "external", "resources")
TARGET = [SCOPE, "rework", 3, "rev3"]
SENT = ["host", "project", "owner", "child", 2, "agent", "model", "high", "read-only"]
RECEIPT = ["host", "project", "child", 2, "proof-id"]
CLEAR = ["terminal", "complete", "latest", "handoff", "idle", "unchanged", "final", "sandbox"]


def samples():
    return {
        "dispatch": dict(scope=SCOPE, controller="owner", owner="owner",
                         sources={n: [SCOPE, "clear"] for n in CHECKS}),
        "review": dict(policy="independent", candidate="v2", current="v2",
                       writers=[["A", "w1"], ["B", "w2"]], complete=True,
                       reviewers=[["C", "r1", "native"]]),
        "approval": dict(request=TARGET, history=True, pending=[],
                         grant=dict(key=TARGET, source="user", ref="turn/7", state="approved")),
        "archive": dict(controller="owner", sent=SENT, live=SENT, ordinary=True,
                        authorized=True, started_by_you=True, status="ready", event="new",
                        pinned=False, archived=False, checked=CLEAR, holds=[]),
        "receipt": dict(target=RECEIPT, seen=RECEIPT, archived=True, stable=True, outcome="now"),
        "delivery": dict(candidate="v2", current="v2", required={"core": "unit", "joint": "integration"},
                         proof={"core": ["v2", "unit", "pass", "test/1"],
                                "joint": ["v2", "integration", "pass", "test/2"]}, open=[]),
        "budget": dict(sizes={"base": 5112, "notes": 12500}, affected={"one": ["base", "notes"]},
                       limits={"one": {"single": {"base": 5120, "notes": "uncapped"},
                                       "total": 18432, "groups": []}},
                       compatible=True),
        "coverage": dict(enabled=True, bound=["project", "account", "tool", "v2"],
                         actual=["project", "account", "tool", "v2"], expected=["a", "b"],
                         supplied=["a", "b"], checked=["b", "a"], state="complete"),
    }


GREEN = dict(dispatch="clear", review="independent", approval="granted",
             archive="eligible", receipt="recorded", delivery="evidenced",
             budget="fits", coverage="covered")


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name).resolve()
        plugin = EXPORT("kettu-desk", cls.work)
        cls.script = plugin / "skills/k-engineering/scripts/decide.py"
        cls.decide = staticmethod(runpy.run_path(str(cls.script))["decide"])

    def expect(self, kind, expected, **updates):
        obj = dict(samples()[kind], kind=kind)
        obj.update(updates)
        frozen = copy.deepcopy(obj)
        result = self.decide(obj)
        self.assertEqual(expected, result["decision"], (kind, updates, result))
        self.assertEqual(obj, frozen)
        return result

    def test_each_required_field_matters(self):
        for kind, fields in samples().items():
            self.expect(kind, GREEN[kind])
            for name in fields:
                with self.subTest(kind=kind, missing=name):
                    obj = dict(fields, kind=kind)
                    del obj[name]
                    self.assertNotEqual(self.decide(obj)["decision"], GREEN[kind])
            self.expect(kind, "hold", unexpected="unverified")

    def test_resume_and_unknown_delivery_channel(self):
        for src in CHECKS:
            checks = samples()["dispatch"]["sources"]
            for status in ("running", "queued", "waiting", "unknown", "interrupted",
                           "busy", "finished", "unconfirmed"):
                checks[src] = [SCOPE, status]
                self.assertNotEqual("clear", self.decide(dict(samples()["dispatch"], kind="dispatch",
                                                              sources=checks))["decision"])
            checks[src] = ["other/project/module/ticket", "clear"]
            self.expect("dispatch", "reconcile", sources=checks)
            del checks[src]
            self.assertNotEqual("clear", self.decide(dict(samples()["dispatch"], kind="dispatch",
                                                          sources=checks))["decision"])
        self.expect("dispatch", "reconcile", owner="other")
        checks = samples()["dispatch"]["sources"]
        checks["workflow"] = [SCOPE, "queued"]
        self.expect("dispatch", "track", sources=checks)
        checks["workflow"] = [SCOPE, "clear"]
        checks["resources"] = [SCOPE, "busy"]
        self.expect("dispatch", "wait", sources=checks)
        self.expect("dispatch", "reconcile", planned=["A", "medium", "read-only"],
                    actual=["A", "medium", "full"])
        self.expect("dispatch", "reconcile", planned=["A", "medium", "full"])

    def test_review_excludes_all_writers(self):
        self.expect("review", "ineligible", reviewers=[["a", "r", "native"]])
        for who in ("A", "B"):
            same = [[who, "new", "native"]]
            self.expect("review", "ineligible", reviewers=same)
            self.expect("review", "same_model", policy="project_single", reviewers=same)
        self.expect("review", "ineligible", policy="project_single", reviewers=[["C", "w1", "native"]])
        self.expect("review", "ineligible", reviewers=[["C", "r1", "unverified"]])
        self.expect("review", "ineligible", complete=False)
        self.expect("review", "ineligible", writers=[])
        self.expect("review", "ineligible", current="v3")
        self.expect("review", "ineligible", policy="dual")
        for other in (["C", "r2", "native"], ["D", "r1", "native"], ["A", "r2", "native"]):
            self.expect("review", "ineligible", policy="dual", blind=True,
                        reviewers=[["C", "r1", "native"], other])
        self.expect("review", "ineligible", policy="dual",
                    reviewers=[["C", "r1", "native"], ["D", "r2", "verified"]])
        self.expect("review", "ineligible", policy="dual", blind=True,
                    reviewers=[["C", "r1", "native"], ["D", "r2", "verified"]])
        self.expect("review", "independent", policy="dual", blind=True, allow_verified=True,
                    reviewers=[["C", "r1", "native"], ["D", "r2", "verified"]])

    def test_readonly_requires_a_verified_project_exception(self):
        prompts = [["C", "r1", "verified"]]
        self.expect("review", "ineligible", reviewers=prompts)
        self.expect("review", "ineligible", allow_verified=False, reviewers=prompts)
        self.expect("review", "independent", allow_verified=True, reviewers=prompts)
        self.expect("review", "hold", allow_verified=1, reviewers=prompts)
        self.expect("review", "ineligible", allow_verified=True, reviewers=[["C", "r1", "prompt"]])
        self.expect("review", "ineligible", allow_verified=True, reviewers=[["B", "r1", "verified"]])

    def test_decisions_are_scoped_and_deduplicated(self):
        self.expect("approval", "ask", grant=None)
        self.expect("approval", "pending", pending=[TARGET], grant=None)
        self.expect("approval", "reconcile", history=False)
        self.expect("approval", "reconcile", pending=[TARGET])
        grant = samples()["approval"]["grant"]
        for pos, changed in enumerate(("host/project/other/ticket", "publish", 4, "rev4")):
            request = TARGET.copy()
            request[pos] = changed
            self.expect("approval", "ask", request=request)
        for state in ("spent", "revoked", "denied", "expired"):
            self.expect("approval", "blocked", grant=dict(grant, state=state))
        for source in ("relay", "summary", "notification"):
            self.expect("approval", "reconcile", grant=dict(grant, source=source))
        self.expect("approval", "reconcile", grant=dict(grant, ref=""))
        self.expect("approval", "granted", grant=dict(grant, source="project"))

    def test_closeout_omitted_indicators_need_other_proof(self):
        for indicators in ({}, {"running_work": []}, {"waiting_requests": 0},
                           {"running_work": [], "waiting_requests": 0}):
            self.expect("archive", "eligible", status="closed", **indicators)
            for field in CLEAR:
                self.expect("archive", "keep", checked=[x for x in CLEAR if x != field], **indicators)
        for bad in (dict(running_work=["job"]), dict(waiting_requests=1), dict(pinned=True),
                    dict(started_by_you=False), dict(ordinary=False), dict(authorized=False),
                    dict(controller="another"), dict(status="failed"), dict(status="running"),
                    dict(status="awaiting_permission"), dict(event="duplicate"),
                    dict(event="pending"), dict(archived=True)):
            candidate = dict(samples()["archive"], kind="archive") | bad
            self.assertNotEqual("eligible", self.decide(candidate)["decision"])
        for reason in ("takeover", "user", "queued", "retry", "reuse", "unassigned", "lease"):
            self.expect("archive", "keep", holds=[reason])
        for val in (False, None, -1, "0"):
            self.assertNotEqual("eligible", self.decide(
                dict(samples()["archive"], kind="archive", waiting_requests=val))["decision"])
        self.expect("archive", "skip", archived=True)
        self.expect("archive", "skip", event="duplicate")
        self.expect("archive", "recheck", event="pending")

    def test_every_identity_field_is_bound(self):
        for pos in range(len(SENT)):
            observed = SENT.copy()
            observed[pos] = 3 if pos == 4 else "other"
            self.expect("archive", "keep", live=observed)
        for pos in range(len(RECEIPT)):
            seen = RECEIPT.copy()
            seen[pos] = 3 if pos == 3 else "other"
            self.expect("receipt", "pending", seen=seen)
        for outcome in ("after_turn", "refused", "unknown"):
            self.expect("receipt", "pending", outcome=outcome)
        self.expect("receipt", "pending", archived=False)
        self.expect("receipt", "recorded", outcome="recheck")
        self.expect("receipt", "conflict", outcome="after_turn", stable=False)
        self.expect("receipt", "conflict", outcome="recheck", stable=False)
        self.expect("receipt", "conflict", stable=False)

    def test_missing_or_ambiguous_metadata_never_opens_a_gate(self):
        for field, bad in (("pinned", 0), ("archived", None), ("started_by_you", 1),
                           ("running_work", None), ("checked", CLEAR + ["idle"])):
            expected = "keep" if field == "running_work" else "hold"
            self.expect("archive", expected, **{field: bad})
        for pos, value in ((0, "unknown"), (1, ""), (2, None), (4, True), (6, "?"), (8, "-")):
            observed = SENT.copy()
            observed[pos] = value
            self.expect("archive", "keep", sent=observed, live=observed)
        self.expect("archive", "keep", live=SENT[:4] + [True] + SENT[5:])
        self.expect("approval", "hold", request=[SCOPE, "rework", True, "rev3"])
        self.expect("review", "hold", reviewers=[["unknown", "r", "native"]])
        self.expect("approval", "pending", pending=[TARGET, TARGET], grant=None)
        rule = samples()["budget"]["limits"]["one"]
        self.expect("budget", "hold", limits={"one": dict(rule, groups=[[100, ["base", "base"]]])})
        self.expect("budget", "over", affected={"one": ["base", "notes"], "two": ["base", "notes"]},
                    limits={"one": rule, "two": dict(rule, total=17000)})

    def test_evidence_cannot_move_between_layers(self):
        required = {"ui": "mock", "api": "live", "signoff": "user", "ship": "release"}
        result = self.expect("delivery", "incomplete", required=required, proof={
            "ui": ["v2", "mock", "pass", "demo"], "api": ["v2", "mock", "pass", "demo"],
            "signoff": ["v2", "user", "skipped", "n/a"], "ship": ["v1", "release", "pass", "old"]})
        self.assertEqual(["api", "ship", "signoff"], result["missing"])
        self.assertEqual({"api": "wrong_layer", "signoff": "skipped", "ship": "stale"}, result["gaps"])
        result = self.expect("delivery", "incomplete", proof={"core": ["v2", "unit", "fail", "e"]})
        self.assertEqual({"core": "fail", "joint": "unverified"}, result["gaps"])
        no_ref = self.expect("delivery", "incomplete", proof={"core": ["v2", "unit", "pass", "n/a"]})
        self.assertEqual("unverified", no_ref["gaps"]["core"])
        self.expect("delivery", "incomplete", current="v3")
        self.expect("delivery", "incomplete", proof={"core": ["v2", "unit", "pass", "ok"]})
        self.expect("delivery", "incomplete", proof={"core": ["v2", "unit", "pass", ""]})
        self.expect("delivery", "partial", open=[["integration", "owner", "backend-ready"]])
        self.expect("delivery", "hold", open=[["issue", "", "unknown"]])
        self.expect("delivery", "hold", required={})
        self.expect("delivery", "hold", proof={"unrequested": ["v2", "unit", "pass", "e"]})

    def test_profile_and_aggregate_limits_are_independent(self):
        result = self.expect("budget", "over", sizes={"base": 5130, "notes": 12500})
        self.assertEqual(result["over"], ["one"])
        self.expect("budget", "over", sizes={"base": 5000, "notes": 14000})
        self.expect("budget", "fits", sizes={"base": 5120, "notes": 13312})
        self.expect("budget", "hold", sizes={"base": -5, "notes": 12500})
        self.expect("budget", "hold", affected={"one": ["base", "notes"], "two": ["base"]})
        self.expect("budget", "hold", compatible=False)
        self.expect("budget", "hold", sizes={"base": 100})
        self.expect("budget", "hold", limits={"one": []})

    def test_partial_limit_inventory_must_not_pass(self):
        self.expect("budget", "hold", sizes={"a": 6, "b": 6}, affected=["P"],
                    limits={"P": [[10, ["a"]], [10, ["b"]]]})
        shared = dict(sizes={"a": 6, "b": 6}, affected={"P": ["a", "b"]})
        rule = {"single": {"a": 10, "b": 10}, "total": 10, "groups": []}
        self.expect("budget", "over", **shared, limits={"P": rule})
        for key in rule:
            partial = {k: v for k, v in rule.items() if k != key}
            self.expect("budget", "hold", **shared, limits={"P": partial})
        for invalid in (None, False, -1, "unknown", {}):
            self.expect("budget", "hold", **shared, limits={"P": dict(rule, total=invalid)})
        self.expect("budget", "hold", **shared, limits={"P": dict(rule, single={"a": 10})})
        explicit = dict(rule, total="uncapped")
        self.expect("budget", "fits", **shared, limits={"P": explicit})
        self.expect("budget", "over", **shared, limits={"P": dict(explicit, groups=[[11, ["a", "b"]]])})
        self.expect("budget", "hold", **shared, limits={"P": dict(explicit, groups=[[11, ["z"]]])})

    def test_optional_checks_never_claim_unobserved_files(self):
        self.expect("coverage", "unverified", enabled=False)
        self.expect("coverage", "unverified", actual=["project", "other", "tool", "v2"])
        self.expect("coverage", "unverified", actual=["project", "account", "tool", "v1"])
        self.expect("coverage", "unverified", supplied=["b", "a", "unrelated"])
        self.expect("coverage", "unverified", checked=["a"])
        self.expect("coverage", "unverified", state="skipped")

    def test_examples_in_both_bundles(self):
        standalone = EXPORT("k-engineering", self.work)
        self.assertEqual(self.script.read_bytes(), (standalone / "scripts/decide.py").read_bytes())
        expected = ["track", "same_model", "ask", "eligible", "pending",
                    "incomplete", "over", "unverified"]
        examples = []
        for skill in (standalone, self.script.parents[1]):
            source = (skill / "references/decisions.md").read_text(encoding="utf8")
            groups = re.findall(r"```json\n(.*?)\n```", source, re.S)
            rows = [obj for block in groups for obj in json.loads(block)]
            self.assertEqual([self.decide(o)["decision"] for o in rows], expected)
            self.assertEqual(set(row["kind"] for row in rows), set(GREEN))
            examples.append(rows)
        self.assertEqual(examples[0], examples[1])

    def test_cli_rejects_bad_inputs_and_creates_nothing(self):
        root = self.work / "empty"
        root.mkdir()
        def invoke(data):
            return subprocess.run(
                [sys.executable, "-IB", str(self.script)], input=data, capture_output=True,
                cwd=root, env=dict(os.environ, HOME=str(root), USERPROFILE=str(root)), timeout=10)
        cases = [dict(row, kind=kind) for kind, row in samples().items()]
        response = invoke(json.dumps(cases).encode())
        self.assertEqual(0, response.returncode, response.stderr)
        self.assertEqual([row["decision"] for row in json.loads(response.stdout)], list(GREEN.values()))
        for bad in (b"", b"null", b"[]", b"[\xff]", b"x" * 65537, b'{"kind":"a","kind":"b"}',
                    b'{"kind":"unknown","value":"do-not-echo"}', b'{"n":NaN}'):
            result = invoke(bad)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(b"do-not-echo", result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["decision"], "hold")
        self.assertFalse(list(root.iterdir()))


if __name__ == "__main__":
    unittest.main()
