"""Compare explicit JSON observations. No filesystem, network or subprocess access."""

import json
from typing import NamedTuple


class Number(NamedTuple):
    """Distinct from JSON strings, arrays and booleans. Never round via float."""

    literal: str


class Invalid(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def pairs(items):
    obj = {}
    for key, value in items:
        require(key not in obj, "JSON 存在重复字段 " + key[:60])
        obj[key] = value
    return obj


def loads(data):
    obj = json.loads(
        data, object_pairs_hook=pairs, parse_int=Number, parse_float=Number
    )
    # Reject non-JSON constants and unpaired surrogates.
    json.dumps(obj, allow_nan=False, ensure_ascii=False).encode("utf-8")
    return obj


def nonempty(s):
    return isinstance(s, str) and bool(s.strip())


def same(a, b):
    return a == b


def missing(expected, actual):
    """A partial object is not evidence that a behavior changed."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        return expected.keys() != actual.keys() or any(
            missing(expected[k], actual[k]) for k in expected
        )
    if isinstance(expected, list) and isinstance(actual, list):
        return any(missing(x, y) for x, y in zip(expected, actual))
    return False


def evaluate(rule, obs):
    if not isinstance(obs, dict) or obs.get("status") != "done" or "value" not in obs:
        return "缺证"
    require(set(obs) == {"status", "value"}, "invalid observation")
    target = rule["expected"]
    value = obs["value"]
    if not isinstance(value, dict) or not value:
        return "缺证"
    if same(target, value):
        return "匹配"
    if "counterexample" in rule and same(rule["counterexample"], value):
        return "复现"
    return "缺证" if missing(target, value) else "变化"


def audit(plan_bytes, evidence_bytes):
    plan = loads(plan_bytes)
    evidence = loads(evidence_bytes)
    require(
        isinstance(plan, dict)
        and set(plan) == {"candidate", "checks"}
        and nonempty(plan["candidate"]),
        "invalid plan",
    )
    checks = plan["checks"]
    require(isinstance(checks, dict) and 1 <= len(checks) <= 128, "invalid checks")
    require(
        isinstance(evidence, dict) and set(evidence) <= {"candidate", "observations"},
        "invalid evidence",
    )
    observed = evidence.get("observations", {})
    require(isinstance(observed, dict), "invalid observations")
    bound = evidence.get("candidate") == plan["candidate"]
    results = []
    for key, rule in checks.items():
        require(
            nonempty(key)
            and isinstance(rule, dict)
            and set(rule) <= {"expected", "counterexample"}
            and isinstance(rule.get("expected"), dict)
            and rule["expected"],
            "invalid check",
        )
        if "counterexample" in rule:
            counter = rule["counterexample"]
            require(
                isinstance(counter, dict)
                and counter
                and not same(counter, rule["expected"])
                and not missing(rule["expected"], counter),
                "invalid counterexample",
            )
        results.append(evaluate(rule, observed.get(key)) if bound else "缺证")
    extra = len(observed.keys() - checks.keys()) if bound else 0
    return {
        "bound": bound,
        "results": results,
        "unmapped": extra,
        "all_matched": not extra and all(result == "匹配" for result in results),
    }
