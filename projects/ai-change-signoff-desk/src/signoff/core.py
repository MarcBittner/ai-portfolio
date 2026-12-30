"""Release gates, signatures and the audit trail. A record is always rebuilt from its signed trail."""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
from datetime import UTC, datetime

KEY = os.environ.get("SIGNOFF_KEY", "demo-only-key").encode()
PIN = "2468"
TOOLS = ["Claude Code", "Claude on AWS Bedrock"]
PEOPLE = {
    "Dev A": "Developer",
    "Dev B": "Developer",
    "QA Lead": "Quality",
}
CHANGES = {
    "CHG-101": {"title": "Round a potency result before the spec limit check", "product": "Bench line (WPF)",
                "tool": "Claude Code", "ai_lines": 64, "lines": 80, "gxp": True, "requirement": "",
                "session": "", "author": "Dev A", "reviewer": "Dev A", "test_on_old": "not run", "tests_pass": True},
    "CHG-102": {"title": "Filter the sample queue by storage condition", "product": "Stability line (Blazor)",
                "tool": "Claude Code", "ai_lines": 120, "lines": 190, "gxp": False, "requirement": "URS-31",
                "session": "session-7f3a", "author": "Dev B", "reviewer": "Dev A", "test_on_old": "failed", "tests_pass": True},
    "CHG-103": {"title": "Draft the certificate of analysis comment", "product": "Stability line (Blazor)",
                "tool": "Personal chatbot account", "ai_lines": 40, "lines": 40, "gxp": True, "requirement": "URS-58",
                "session": "", "author": "Dev B", "reviewer": "Dev A", "test_on_old": "passed", "tests_pass": True},
}
FIXES = {
    "link": ("requirement", "Requirement linked"),
    "session": ("session", "AI session attached"),
    "tool": ("tool", "Redone with an approved tool"),
    "test": ("test_on_old", "New test run on the old code: it failed, as it should"),
    "reviewer": ("reviewer", "Second developer assigned as reviewer"),
}


class Refused(ValueError):
    pass


def _mac(prev: str, entry: dict) -> str:
    body = json.dumps({k: v for k, v in entry.items() if k != "mac"}, sort_keys=True)
    return hmac.new(KEY, (prev + body).encode(), hashlib.sha256).hexdigest()


def broken_at(change_id: str, trail: list) -> int | None:
    """Number of the first entry that was altered, moved or taken from another record."""
    prev = change_id
    for n, e in enumerate(trail, 1):
        if not isinstance(e, dict) or e.get("n") != n or not hmac.compare_digest(str(e.get("mac")), _mac(prev, e)):
            return n
        prev = e["mac"]
    return None


def record_hash(record: dict) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:12]


def replay(change_id: str, trail: list) -> dict:
    record = copy.deepcopy(CHANGES[change_id])
    for e in trail:
        if e["kind"] == "edit":
            record[e["field"]] = e["value"]
    return record


def gates(record: dict, trail: list) -> list[dict]:
    now = record_hash(record)
    signed = {e["role"] for e in trail if e["kind"] == "signature" and e["record"] == now}

    def gate(name, ok, why, fix=None):
        return {"name": name, "ok": bool(ok), "why": why, "fix": None if ok else fix}

    out = [
        gate("Requirement is linked", record["requirement"], record["requirement"] or "No requirement: nothing to trace to", "link"),
        gate("AI tool is approved", record["tool"] in TOOLS, record["tool"], "tool"),
        gate("AI session is on file", record["session"], record["session"] or "No prompt or session record", "session"),
        gate("Test failed before the change and passes now", record["test_on_old"] == "failed" and record["tests_pass"],
             f"On the old code the test {record['test_on_old']}", "test"),
        gate("Reviewer is not the author", record["reviewer"] != record["author"],
             f"Author {record['author']}, reviewer {record['reviewer']}", "reviewer"),
        gate("Developer review signed", "Developer" in signed, "Signed on this version" if "Developer" in signed else "Not signed on this version"),
    ]
    if record["gxp"]:
        out.append(gate("Quality approval signed", "Quality" in signed,
                        "Signed on this version" if "Quality" in signed else "Affects results: Quality must sign"))
    return out


def view(change_id: str, trail: list) -> dict:
    if change_id not in CHANGES or not isinstance(trail, list) or len(trail) > 60:
        raise Refused("Unknown change or trail")
    bad = broken_at(change_id, trail)
    record = copy.deepcopy(CHANGES[change_id]) if bad else replay(change_id, trail)
    checks = gates(record, [] if bad else trail)
    return {"id": change_id, "record": record, "hash": record_hash(record), "gates": checks, "trail": trail,
            "broken_at": bad, "releasable": bad is None and all(g["ok"] for g in checks)}


def act(change_id: str, trail: list, action: dict, now: datetime | None = None) -> dict:
    state = view(change_id, trail)
    if state["broken_at"]:
        raise Refused(f"Audit entry {state['broken_at']} was altered. Start the record again.")
    record = state["record"]
    kind = action.get("kind")
    if kind == "fix":
        name = action.get("fix")
        if name not in FIXES:
            raise Refused("fix: unknown")
        field, text = FIXES[name]
        value = {"link": "URS-12", "session": "session-c41d", "tool": "Claude Code", "test": "failed",
                 "reviewer": "Dev B" if record["author"] != "Dev B" else "Dev A"}[name]
        if name == "link":
            value = str(action.get("value") or value).strip()[:40] or value
        entry = {"kind": "edit", "field": field, "value": value, "text": f"{text}: {value}"}
    elif kind == "sign":
        who = action.get("who")
        if who not in PEOPLE:
            raise Refused("who: choose a signer")
        if action.get("pin") != PIN:
            raise Refused("pin: enter your PIN again to sign")
        role = PEOPLE[who]
        if who == record["author"]:
            raise Refused(f"who: {who} wrote this change and cannot sign it")
        if role == "Developer" and who != record["reviewer"]:
            raise Refused(f"who: {who} is not the assigned reviewer")
        missing = [g["name"] for g in state["gates"] if not g["ok"] and g["fix"]]
        if missing:
            raise Refused("Signing is closed until this is fixed: " + "; ".join(missing))
        meaning = "Reviewed the change" if role == "Developer" else "Approved for release"
        entry = {"kind": "signature", "who": who, "role": role, "record": state["hash"],
                 "text": f"{who} signed: {meaning} (record {state['hash']})"}
    else:
        raise Refused("kind: unknown")
    entry["n"] = len(trail) + 1
    entry["at"] = (now or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M:%S UTC")
    entry["mac"] = _mac(trail[-1]["mac"] if trail else change_id, entry)
    return view(change_id, trail + [entry])


# Made-up figures: three months before the AI-assisted way of working, three months after.
LINES = {
    "Bench line (WPF)": {"before": [21, 2, 9, 58, 0, 41], "after": [13, 4, 14, 55, 72, 37]},
    "Stability line (Blazor)": {"before": [18, 3, 7, 63, 0, 36], "after": [11, 5, 6, 71, 81, 31]},
    "Instrument line (.NET services)": {"before": [26, 1, 5, 49, 0, 52], "after": [24, 1, 5, 52, 23, 55]},
}
MEASURES = [("Cycle time, days", "lower"), ("Releases a quarter", "higher"), ("Defects that reached customers", "lower"),
            ("Test coverage, %", "higher"), ("Developers using the tools, %", "higher"), ("Cost per release, $ thousand", "lower")]


def impact() -> list[dict]:
    out = []
    for name, m in LINES.items():
        rows = [{"measure": label, "before": b, "after": a,
                 "change": "same" if a == b else "better" if (a < b) == (want == "lower") else "worse"}
                for (label, want), b, a in zip(MEASURES, m["before"], m["after"])]
        by = {r["measure"]: r["change"] for r in rows}
        faster = by["Cycle time, days"] == "better"
        quality = [k for k in ("Defects that reached customers", "Test coverage, %") if by[k] == "worse"]
        if m["after"][4] < 50:
            verdict = "Not adopted yet: coach the team before judging the tools"
        elif faster and quality:
            verdict = "Faster, but quality fell: do not count this as a gain"
        elif faster:
            verdict = "Faster with quality held: spread this practice"
        else:
            verdict = "No speed gain: look at the workflow"
        out.append({"line": name, "rows": rows, "verdict": verdict})
    return out
