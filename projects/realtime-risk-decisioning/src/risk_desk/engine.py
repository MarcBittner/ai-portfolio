"""Deterministic decision engine. Rules are data, so a proposed rule can be validated and replayed."""

from __future__ import annotations

import operator

from .data import FIELDS

OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le, "==": operator.eq}
ACTIONS = ("review", "decline")
SEVERITY = {"approve": 0, "review": 1, "decline": 2}

BASE_RULES = [
    {"id": "FR-101", "domain": "fraud", "name": "Card testing burst", "action": "decline",
     "when": [["attempts_10m", ">=", 6], ["amount", "<", 10]]},
    {"id": "FR-102", "domain": "fraud", "name": "Foreign IP, high amount", "action": "review",
     "when": [["country_mismatch", "==", 1], ["amount", ">", 500]]},
    {"id": "CR-201", "domain": "credit", "name": "Thin identity on a new account", "action": "decline",
     "when": [["identity_match", "<", 0.6], ["account_age_days", "<", 90]]},
    {"id": "AML-301", "domain": "compliance", "name": "Repeated deposits under 10,000", "action": "review",
     "when": [["cash_deposits_7d", ">=", 3]]},
]


def validate_rule(rule: object) -> list[str]:
    if not isinstance(rule, dict):
        return ["rule is not an object"]
    errors = []
    if rule.get("action") not in ACTIONS:
        errors.append("action must be review or decline (an agent can never add an auto-approve)")
    when = rule.get("when")
    if not isinstance(when, list) or not 1 <= len(when) <= 4:
        return errors + ["a rule needs 1 to 4 conditions"]
    for c in when:
        if not (isinstance(c, list) and len(c) == 3):
            errors.append("each condition is [field, operator, number]")
        elif not isinstance(c[0], str) or c[0] not in FIELDS:
            errors.append(f"unknown field {c[0]!r}")
        elif not isinstance(c[1], str) or c[1] not in OPS:
            errors.append(f"unknown operator {c[1]!r}")
        elif isinstance(c[2], bool) or not isinstance(c[2], (int, float)):
            errors.append("value must be a number")
    return errors


def describe(rule: dict) -> str:
    return " and ".join(f"{f} {op} {v:g}" for f, op, v in rule["when"])


def decide(txn: dict, rules: list[dict], missing: frozenset[str] = frozenset()) -> dict:
    """A rule whose input is unavailable cannot clear a payment: it fails to review."""
    fired, degraded = [], []
    verdict = "approve"
    for r in rules:
        action = r["action"]
        known = [c for c in r["when"] if c[0] not in missing]
        if not all(OPS[op](txn[f], v) for f, op, v in known):
            continue
        if len(known) < len(r["when"]):
            action = "review"
            degraded.append(r["id"])
        else:
            fired.append(r["id"])
        if SEVERITY[action] > SEVERITY[verdict]:
            verdict = action
    return {"verdict": verdict, "fired": fired, "degraded": degraded}


def score(rows: list[dict], rules: list[dict]) -> dict:
    caught: dict[str, list[int]] = {}
    flagged_legit = legit = flagged = flagged_bad = 0
    for t in rows:
        hit = decide(t, rules)["verdict"] != "approve"
        flagged += hit
        if t["label"] == "legit":
            legit += 1
            flagged_legit += hit
        else:
            c = caught.setdefault(t["label"], [0, 0])
            c[0] += hit
            c[1] += 1
            flagged_bad += hit
    return {
        "recall": {k: {"caught": v[0], "total": v[1]} for k, v in sorted(caught.items())},
        "false_positive_rate": round(flagged_legit / legit, 4) if legit else 0.0,
        "precision": round(flagged_bad / flagged, 4) if flagged else 0.0,
        "flagged": flagged,
    }


MIN_PRECISION = 0.6
MAX_FPR_INCREASE = 0.005


def backtest(rows: list[dict], rules: list[dict], candidate: dict) -> dict:
    before, after = score(rows, rules), score(rows, rules + [candidate])
    new = [t for t in rows
           if decide(t, [candidate])["verdict"] != "approve" and decide(t, rules)["verdict"] == "approve"]
    bad = sum(t["label"] != "legit" for t in new)
    precision = round(bad / len(new), 4) if new else 0.0
    delta = round(after["false_positive_rate"] - before["false_positive_rate"], 4)
    checks = [
        {"name": "catches fraud the live rules miss", "ok": bad > 0, "value": f"{bad} more"},
        {"name": f"new flags are at least {MIN_PRECISION:.0%} fraud", "ok": precision >= MIN_PRECISION,
         "value": f"{precision:.0%}"},
        {"name": f"false positives rise by at most {MAX_FPR_INCREASE:.1%}", "ok": delta <= MAX_FPR_INCREASE,
         "value": f"+{delta:.2%}"},
    ]
    return {"before": before, "after": after, "newly_flagged": len(new), "checks": checks,
            "passed": all(c["ok"] for c in checks)}
