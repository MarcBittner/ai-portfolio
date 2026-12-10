"""The note to portfolio leadership, and the checks any model rewording has to pass."""

import re

from change_scorecard.data import AREAS
from change_scorecard.measure import bar_misses, measure

NAMES = {a.key: a.name for a in AREAS}
FIELDS = ("headline", "risk", "action")


def rules_note(changes: list[dict]) -> dict:
    rows = [measure(a.key, changes) for a in AREAS]
    by = {v: [r for r in rows if r["verdict"] == v] for v in {r["verdict"] for r in rows}}
    good = by.get("EXPAND", [])
    bad = by.get("TIGHTEN", [])
    slow = by.get("SLOW_REVIEW", [])
    cites: list[str] = []

    head = (
        " ".join(
            f"In {NAMES[r['area']]}, agent-written changes are reviewed in {r['agent']['review_h']} h "
            f"against {r['hand']['review_h']} h by hand with no measurable loss in quality."
            for r in good
        )
        or "No company yet shows agents helping without a cost."
    )

    risks = []
    for r in bad:
        ids = [c["id"] for c in bar_misses(r["area"], changes, 3)]
        cites += ids
        risks.append(
            f"{NAMES[r['area']]}: {r['agent']['defect_pct']}% of agent-written changes escaped a "
            f"defect against {r['hand']['defect_pct']}% by hand, and tests came with "
            f"{r['agent']['tests_pct']}% against {r['hand']['tests_pct']}%."
            + (f" Examples: {', '.join(ids)}." if ids else "")
        )
    for r in slow:
        risks.append(
            f"{NAMES[r['area']]}: review takes {r['agent']['review_h']} h for agent-written changes "
            f"against {r['hand']['review_h']} h."
        )
    risk = " ".join(risks) or "No company is measurably worse with agents."

    action = " ".join(f"{NAMES[r['area']]}: {r['next']}" for r in bad + slow) or (
        "No process change this quarter."
    )
    return {"headline": head, "risk": risk, "action": action, "cites": cites}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"CHG-\d+", " ", text)))


def validate(reply: object, rules: dict) -> tuple[dict | None, list[str]]:
    if not isinstance(reply, dict) or not all(
        isinstance(reply.get(k), str) and reply[k].strip() for k in FIELDS
    ):
        return None, ["reply must have non-empty headline, risk and action"]
    text = " ".join(reply[k] for k in FIELDS)
    allowed = " ".join(rules[k] for k in FIELDS)
    problems = []
    for cid in sorted(set(re.findall(r"CHG-\d+", text)) - set(rules["cites"])):
        problems.append(f"cites {cid}, which is not part of the evidence")
    for num in sorted(_numbers(text) - _numbers(allowed)):
        problems.append(f"states {num}, a number code did not compute")
    for name in NAMES.values():
        if name in rules["risk"] and name.lower() not in reply["risk"].lower():
            problems.append(f"drops the risk in {name}")
    if problems:
        return None, problems
    return {k: reply[k].strip() for k in FIELDS}, []
