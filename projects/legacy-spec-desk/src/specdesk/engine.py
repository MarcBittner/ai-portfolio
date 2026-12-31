"""Readers, checks and mapping. No language model: both readers are written code."""

import hashlib
import json
import re
import threading

from .data import CASES

FIELDS = ("request.amount", "request.category", "request.cost_center", "request.vendor_new", "requester.id", "approver.id")
_VALUE = r'(?:-?\d{1,9}(?:\.\d{1,4})?|"[^"]{0,40}"|TRUE|FALSE|[a-z_]+\.[a-z_]+)'
_COND = re.compile(rf"\s*([a-z_]+\.[a-z_]+)\s*(>=|<=|<>|=|>|<)\s*({_VALUE})\s*")
_RULE = re.compile(r'IF\s(.+)\sTHEN\s+(REQUIRE|REJECT)\s+"([A-Za-z0-9 _-]{1,40})"')
_COMMENT = re.compile(r"'.*?\bover (\d{1,9})\b.*?\bneeds? (?:a |an )?([a-z]+)")
_COLUMN = re.compile(r"\s*([a-z_]{1,30})\s+(?:DECIMAL|VARCHAR|BOOLEAN|INTEGER)\b(.*)")
_CHECK = re.compile(r"CHECK\s*\(\s*([a-z_]+)\s*(>=|<=|>|<)\s*(-?\d{1,9})\s*\)")
STEPS = ("inventory", "read", "cite", "replay", "map")


def _value(token):
    if token in ("TRUE", "FALSE"):
        return {"lit": token == "TRUE"}
    if token.startswith('"'):
        return {"lit": token[1:-1]}
    if token[0].isdigit() or token[0] == "-":
        return {"lit": float(token)}
    return {"field": token}


def read_code(rules):
    found, unread = [], []
    for n, line in enumerate(rules.splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("'"):
            continue
        m = _RULE.fullmatch(text)
        conds = []
        if m:
            for part in re.split(r"\sAND\s", m[1]):
                c = _COND.fullmatch(part)
                if not c or c[1] not in FIELDS or (c[3][0].islower() and c[3] not in FIELDS):
                    conds = []
                    break
                conds.append([c[1], c[2], _value(c[3])])
        if not conds:
            unread.append({"file": "rules.bas", "line": n, "text": text})
            continue
        found.append({"reader": "code", "file": "rules.bas", "line": n, "quote": text, "kind": m[2].lower(), "who": m[3], "when": conds})
    return found, unread


def read_comments(rules):
    found = []
    for n, line in enumerate(rules.splitlines(), 1):
        m = _COMMENT.match(line.strip())
        if m:
            found.append({"reader": "comment", "file": "rules.bas", "line": n, "quote": line.strip(), "kind": "require",
                          "who": m[2], "when": [["request.amount", ">", {"lit": float(m[1])}]]})
    return found


def read_schema(schema):
    found, unread, columns = [], [], {}
    for n, line in enumerate(schema.splitlines(), 1):
        text = line.strip().rstrip(",")
        if not text or text.startswith(("CREATE TABLE", ")", "--")):
            continue
        m = _COLUMN.fullmatch(text)
        if not m:
            unread.append({"file": "schema.sql", "line": n, "text": text})
            continue
        name = "request." + m[1]
        columns[m[1]] = text.split()[1]
        base = {"reader": "schema", "file": "schema.sql", "line": n, "quote": text, "kind": "valid", "who": m[1]}
        if "NOT NULL" in m[2]:
            found.append({**base, "when": [[name, "present", {"lit": True}]]})
        check = _CHECK.search(m[2])
        if check and check[1] == m[1]:
            found.append({**base, "when": [[name, check[2], {"lit": float(check[3])}]]})
        elif "CHECK" in m[2]:
            unread.append({"file": "schema.sql", "line": n, "text": text})
    return found, unread, columns


def _get(case, field):
    group, name = field.split(".")
    return case["input"].get(group, {}).get(name)


def holds(conds, case):
    for field, op, value in conds:
        left = _get(case, field)
        right = _get(case, value["field"]) if "field" in value else value["lit"]
        if op == "present":
            ok = left is not None
        elif left is None or right is None:
            ok = False
        elif op in ("=", "<>"):
            ok = (left == right) == (op == "=")
        elif isinstance(left, (int, float)) and isinstance(right, (int, float)):
            ok = {">": left > right, "<": left < right, ">=": left >= right, "<=": left <= right}[op]
        else:
            ok = False
        if not ok:
            return False
    return True


def statement(c):
    if c["kind"] == "valid":
        field, op, value = c["when"][0]
        return f"{field} is required" if op == "present" else f"{field} must be {op} {value['lit']:g}"
    parts = []
    for field, op, value in c["when"]:
        v = value.get("field", value.get("lit"))
        if isinstance(v, bool):
            v = str(v).upper()
        elif isinstance(v, float):
            v = f"{v:g}"
        parts.append(f"{field} {op} {v}")
    verb = f"needs {c['who']} approval" if c["kind"] == "require" else f"is rejected ({c['who']})"
    return f"A request {verb} when " + " and ".join(parts)


def replay(c, cases):
    if c["kind"] == "valid":
        tried = [x for x in cases if not x["outcome"]["rejected"]]
        bad = [x["id"] for x in tried if not holds(c["when"], x)]
    elif c["kind"] == "reject":
        tried = [x for x in cases if holds(c["when"], x)]
        bad = [x["id"] for x in tried if not x["outcome"]["rejected"]]
    else:
        tried = [x for x in cases if not x["outcome"]["rejected"] and holds(c["when"], x)]
        bad = [x["id"] for x in tried if c["who"] not in x["outcome"]["approvals"]]
    return [x["id"] for x in tried], bad


def unexplained(reqs, cases):
    """Recorded behaviour that no passing rule read from code accounts for."""
    out = []
    good = [r for r in reqs if r["passed"] and r["reader"] == "code"]
    for x in cases:
        for who in x["outcome"]["approvals"]:
            if not any(r["kind"] == "require" and r["who"] == who and holds(r["when"], x) for r in good):
                out.append({"case": x["id"], "what": f"{who} approval", "request": x["input"]["request"]})
        if x["outcome"]["rejected"] and not any(r["kind"] == "reject" and holds(r["when"], x) for r in good):
            out.append({"case": x["id"], "what": "rejection", "request": x["input"]["request"]})
    return out


def _step(name, state, rules, schema):
    if name == "inventory":
        return {"files": {"rules.bas": len(rules.splitlines()), "schema.sql": len(schema.splitlines())}, "cases": len(CASES)}
    if name == "read":
        code, unread = read_code(rules)
        sch, unread2, columns = read_schema(schema)
        found = code + read_comments(rules) + sch
        for i, c in enumerate(found, 1):
            c["id"] = f"R{i}"
            c["statement"] = statement(c)
        return {"found": found[:80], "unread": (unread + unread2)[:20], "columns": columns}
    if name == "cite":
        src = {"rules.bas": rules.splitlines(), "schema.sql": schema.splitlines()}
        return {c["id"]: c["quote"] in src[c["file"]][c["line"] - 1] for c in state["read"]["found"]}
    if name == "replay":
        out = []
        for c in state["read"]["found"]:
            tried, bad = replay(c, CASES)
            why = ""
            if not state["cite"][c["id"]]:
                why = "the quoted line is not in the source"
            elif bad:
                why = f"recorded behaviour contradicts it in {len(bad)} of {len(tried)} cases"
            elif not tried:
                why = "no recorded case exercises it, so nothing shows it is true"
            deps = sorted({f for f, _, _ in c["when"]} | {v["field"] for _, _, v in c["when"] if "field" in v})
            out.append({**c, "tried": tried, "contradicted": bad, "passed": not why, "why": why, "depends": deps})
        return {"requirements": out, "unexplained": unexplained(out, CASES)}
    passing = [r for r in state["replay"]["requirements"] if r["passed"]]
    return {
        "record type": [f"{k} ({v})" for k, v in state["read"]["columns"].items()],
        "user groups": sorted({r["who"] for r in passing if r["kind"] == "require"}),
        "decision rules": [r["id"] for r in passing if r["kind"] != "valid"],
        "interface validations": [r["id"] for r in passing if r["kind"] == "valid"],
    }


class Jobs:
    """Checkpoints keyed by step and input hash, so a resumed run never redoes finished work."""

    def __init__(self, keep=400):
        self.done, self.keep, self.lock = {}, keep, threading.Lock()

    def run(self, rules, schema, crash_after=None, flaky=True, run_id=""):
        with self.lock:
            return self._run(rules, schema, crash_after, flaky, run_id)

    def _run(self, rules, schema, crash_after, flaky, run_id):
        state, log = {}, []
        digest = hashlib.sha256(json.dumps([run_id, rules, schema]).encode()).hexdigest()[:12]
        for i, name in enumerate(STEPS):
            key = f"{digest}:{name}"
            if key in self.done:
                state[name] = json.loads(self.done[key])
                log.append({"step": name, "status": "reused from checkpoint", "key": key, "attempts": 0})
            else:
                attempts = 1
                # one simulated timeout, so the retry is visible
                if name == "replay" and flaky:
                    log.append({"step": name, "status": "simulated timeout, retrying", "key": key, "attempts": 1})
                    attempts = 2
                state[name] = _step(name, state, rules, schema)
                self.done[key] = json.dumps(state[name])
                while len(self.done) > self.keep:
                    self.done.pop(next(iter(self.done)))
                log.append({"step": name, "status": "done", "key": key, "attempts": attempts})
            if crash_after == i + 1 and i + 1 < len(STEPS):
                return {"status": "interrupted", "log": log, "next": STEPS[i + 1]}
        return {"status": "complete", "log": log, **state["replay"], "unread": state["read"]["unread"], "model": state["map"]}


def package(result, approved):
    reqs = {r["id"]: r for r in result["requirements"]}
    refused = [{"id": i, "why": reqs[i]["why"] if i in reqs else "no such requirement"} for i in approved if i not in reqs or not reqs[i]["passed"]]
    cases = {x["id"]: x for x in CASES}
    specs = [
        {"id": i, "statement": reqs[i]["statement"], "source": f"{reqs[i]['file']}:{reqs[i]['line']}", "quote": reqs[i]["quote"],
         "tests": [{"case": t, "given": cases[t]["input"], "then": cases[t]["outcome"]} for t in reqs[i]["tried"][:3]]}
        for i in approved if i in reqs and reqs[i]["passed"]
    ]
    return {"specs": specs, "refused": refused, "open_questions": result["unexplained"]}
