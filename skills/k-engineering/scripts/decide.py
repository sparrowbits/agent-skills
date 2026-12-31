"""Offline advisory checks for normalized observations. JSON on stdin/stdout only."""

import json
import sys


def require(condition):
    if not condition:
        raise ValueError("incomplete observation")


def token(x):
    return (type(x) is str and 0 < len(x) <= 256 and x == x.strip() and x.isprintable()
            and x.casefold() not in {"?", "-", "unknown", "null", "n/a", "none", "未知", "未核"})


def natural(x):
    return type(x) is int and x >= 0


def vector(row, width, counter=None):
    return type(row) is list and len(row) == width and all(
        natural(x) and x > 0 if i == counter else token(x) for i, x in enumerate(row)
    )


def identifiers(items, *, empty=False):
    require(type(items) is list and (empty or items) and all(map(token, items)))
    require(len(set(items)) == len(items))
    return set(items)


def fields(obj, required, optional=""):
    keys = set(required.split())
    require(keys <= obj.keys() <= keys.union(optional.split()))
    require(all(type(obj[k]) is bool for k in BOOL_FIELDS.intersection(obj)))


def result(decision, reason, **extra):
    return {"decision": decision, "reason": reason, **extra}


BOOL_FIELDS = frozenset(
    "authorized ordinary archived pinned started_by_you complete history enabled compatible "
    "blind stable allow_verified".split()
)
SOURCES = frozenset("board sessions workflow tree external resources".split())
PROOF = frozenset("terminal complete latest handoff idle unchanged final sandbox".split())


def dispatch(x):
    fields(x, "scope controller owner sources", "planned actual")
    require(all(token(x[k]) for k in ("controller", "owner", "scope")))
    if x["controller"] != x["owner"]:
        return result("reconcile", "owner")
    if "planned" in x or "actual" in x:
        if not vector(x.get("planned"), 3) or x["planned"] != x.get("actual"):
            return result("reconcile", "configuration")
    sources = x["sources"]
    require(type(sources) is dict and sources.keys() == SOURCES)
    states = {}
    for name, row in sources.items():
        if not vector(row, 2) or row[0] != x["scope"]:
            return result("reconcile", "scope")
        states[name] = row[1]
    if set(states.values()) - {"clear", "running", "queued", "waiting", "busy", "finished"}:
        return result("reconcile", "incomplete_source")
    if any(states[n] != "clear" for n in SOURCES - {"resources"}):
        return result("track", "existing_work")
    if states["resources"] != "clear":
        return result("wait", "shared_resource")
    return result("clear", "no_observed_conflict")


def review(x):
    fields(x, "policy candidate current writers complete reviewers", "blind allow_verified")
    policy = x["policy"]
    require(policy in ("project_single", "independent", "dual"))
    require(token(x["candidate"]) and token(x["current"]))
    if not x["complete"] or x["candidate"] != x["current"]:
        return result("ineligible", "stale_or_incomplete")
    writers, readers = x["writers"], x["reviewers"]
    require(type(writers) is list and all(vector(w, 2) for w in writers))
    require(type(readers) is list and all(vector(r, 3) for r in readers))
    if not writers or len(readers) != (2 if policy == "dual" else 1):
        return result("ineligible", "missing_participants")
    if policy == "dual" and x.get("blind") is not True:
        return result("ineligible", "blindness_unconfirmed")
    modes = ("native", "verified") if x.get("allow_verified") is True else ("native",)
    if any(r[2] not in modes for r in readers):
        return result("ineligible", "read_boundary")
    for column in (1, 0):  # An original writing session can never requalify.
        def identity(row):
            return row[column] if column else row[column].casefold()

        seen = {identity(r) for r in readers}
        if len(seen) != len(readers):
            return result("ineligible", "duplicate_reviewer")
        if seen.intersection(identity(w) for w in writers):
            if column == 0 and policy == "project_single":
                return result("same_model", "local_review_only")
            return result("ineligible", "writer_overlap")
    return result("independent", "eligibility_only")


def approval(x):
    fields(x, "request history pending grant")
    request, pending, grant = x["request"], x["pending"], x["grant"]
    require(vector(request, 4, 2) and type(pending) is list)
    require(all(vector(row, 4, 2) for row in pending))
    if not x["history"]:
        return result("reconcile", "missing_history")
    if grant is not None:
        require(type(grant) is dict)
        fields(grant, "key source ref state")
        require(vector(grant["key"], 4, 2))
        if grant["source"] not in ("user", "project") or not token(grant["ref"]):
            return result("reconcile", "unverified_source")
    if request in pending:
        if grant is not None and grant["key"] == request:
            return result("reconcile", "conflict")
        return result("pending", "reuse_request")
    if grant is None or grant["key"] != request:
        return result("ask", "no_matching_grant")
    if grant["state"] != "approved":
        return result("blocked", "not_current")
    return result("granted", "exact_scope")


def archive(x):
    fields(x, "controller sent live ordinary authorized started_by_you status event "
           "pinned archived checked holds", "running_work waiting_requests")
    sent, live = x["sent"], x["live"]
    if not (vector(sent, 9, 4) and sent == live and vector(live, 9, 4)
            and sent[2] == x["controller"] and sent[2] != sent[3]):
        return result("keep", "identity_or_round")
    if not (x["ordinary"] and x["started_by_you"] and x["authorized"]) or x["pinned"]:
        return result("keep", "protected")
    if x["archived"] or x["event"] == "duplicate":
        return result("skip", "no_repeat")
    if x["event"] != "new":
        return result("recheck", "pending_receipt")
    if x["status"] not in ("ready", "closed") or x["holds"] != []:
        return result("keep", "not_idle")
    if "running_work" in x and x["running_work"] != []:
        return result("keep", "background")
    if "waiting_requests" in x:
        count = x["waiting_requests"]
        if not natural(count) or count > 0:
            return result("keep", "pending_user")
    # Empty and omitted indicators both need independent evidence.
    if identifiers(x["checked"], empty=True) != PROOF:
        return result("keep", "missing_proof")
    return result("eligible", "refresh_before_action")


def receipt(x):
    fields(x, "target seen archived outcome stable")
    if not x["stable"]:
        return result("conflict", "activity_changed")
    if (x["outcome"] in ("now", "recheck") and x["archived"]
            and vector(x["target"], 5, 3) and vector(x["seen"], 5, 3)
            and x["target"] == x["seen"]):
        return result("recorded", "reply_verified")
    return result("pending", "read_back_next_checkpoint")


def delivery(x):
    fields(x, "candidate current required proof open")
    expected, evidence = x["required"], x["proof"]
    require(token(x["candidate"]) and token(x["current"]))
    require(type(expected) is dict and expected and type(evidence) is dict)
    require(evidence.keys() <= expected.keys())
    require(all(token(k) and token(v) for k, v in expected.items()))
    require(type(x["open"]) is list and all(vector(row, 3) for row in x["open"]))
    gaps = {}
    for name, layer in expected.items():
        row = evidence.get(name)
        if type(row) is not list or len(row) != 4 or not vector(row[:2], 2):
            gaps[name] = "unverified"
        elif x["candidate"] != x["current"] or row[0] != x["current"]:
            gaps[name] = "stale"
        elif row[1] != layer:
            gaps[name] = "wrong_layer"
        elif row[2] in ("skipped", "pending"):
            gaps[name] = row[2]
        elif not token(row[3]) or row[2] not in ("pass", "fail"):
            gaps[name] = "unverified"
        elif row[2] == "fail":
            gaps[name] = "fail"
    if gaps:
        return result("incomplete", "gates", missing=sorted(gaps), gaps=gaps)
    if x["open"]:
        return result("partial", "tracked_obligations")
    return result("evidenced", "specified_gates_only")


def budget(x):
    fields(x, "sizes affected limits compatible")
    sizes, affected, limits = x["sizes"], x["affected"], x["limits"]
    if not x["compatible"]:
        return result("hold", "incompatible")
    require(all(type(obj) is dict and obj for obj in (sizes, affected, limits)))
    require(sizes and all(token(k) and natural(v) for k, v in sizes.items()))
    require(affected.keys() == limits.keys())
    over, used = set(), set()
    for project, spec in limits.items():
        require(token(project) and type(spec) is dict)
        fields(spec, "single total groups")
        files = identifiers(affected[project])
        require(files <= sizes.keys())
        used.update(files)
        single, total = spec["single"], spec["total"]
        require(type(single) is dict and single.keys() == files)
        # A missing limit and an explicitly unrestricted dimension are different.
        for name, limit in single.items():
            if limit == "uncapped":
                continue
            require(natural(limit))
            if sizes[name] > limit:
                over.add(project)
        if total != "uncapped":
            require(natural(total))
            if sum(sizes[k] for k in files) > total:
                over.add(project)
        require(type(spec["groups"]) is list)
        for rule in spec["groups"]:
            require(type(rule) is list and len(rule) == 2 and natural(rule[0]))
            names = identifiers(rule[1])
            require(names <= files)
            if sum(sizes[k] for k in names) > rule[0]:
                over.add(project)
    require(used == sizes.keys())
    if over:
        return result("over", "byte_limit", over=sorted(over))
    return result("fits", "supplied_limits")


def coverage(x):
    fields(x, "enabled bound actual expected supplied checked state")
    if not (x["enabled"] and x["state"] == "complete" and vector(x["bound"], 4)
            and x["bound"] == x["actual"]):
        return result("unverified", "binding_or_skipped")
    expected = identifiers(x["expected"])
    if expected != identifiers(x["supplied"], empty=True) or expected != identifiers(x["checked"], empty=True):
        return result("unverified", "scope")
    return result("covered", "coverage_only")


CHECKERS = {fn.__name__: fn for fn in
            (dispatch, review, approval, archive, receipt, delivery, budget, coverage)}


def decide(observation):
    """Never infer missing permission, a user answer or an action from a check."""
    try:
        require(type(observation) is dict)
        data = observation.copy()
        kind = data.pop("kind")
        require(type(kind) is str and kind in CHECKERS)
        return CHECKERS[kind](data)
    except (KeyError, TypeError, ValueError, RecursionError):
        return result("hold", "invalid_input")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def reject_number(_):
    raise ValueError("integer required")


def main():
    try:
        raw = sys.stdin.buffer.read(65537)
        require(len(raw) <= 65536)
        value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                           parse_constant=reject_number, parse_float=reject_number)
        batch = type(value) is list
        items = value if batch else [value]
        require(1 <= len(items) <= 64)
        results = [decide(item) for item in items]
        require(all(row["reason"] != "invalid_input" for row in results))
        print(json.dumps(results if batch else results[0], separators=(",", ":")))
        return 0
    except (ValueError, RecursionError):
        print(json.dumps(result("hold", "invalid_input")))
        return 2


if __name__ == "__main__":
    sys.exit(main())
