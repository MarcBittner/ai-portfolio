"""Verdicts against thresholds fixed before evaluation, and what each go, hold or stop decision moves."""

import hashlib
import json
from collections import Counter
from math import sqrt

from .data import EVALUATED_ON, LOCKED_ON, WORKSTREAMS

Z = 1.96
BY_ID = {w["id"]: w for w in WORKSTREAMS}
CALLS = ("go", "hold", "stop")


def wilson(passed, total):
    p = passed / total
    d = 1 + Z * Z / total
    mid = (p + Z * Z / (2 * total)) / d
    half = Z * sqrt(p * (1 - p) / total + Z * Z / (4 * total * total)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def judge(criterion, target):
    """'met' and 'missed' need the whole 95% interval on one side of the target."""
    if criterion["kind"] == "share":
        total = len(criterion["items"])
        passed = sum(i["ok"] for i in criterion["items"])
        low, high = wilson(passed, total)
        verdict = "met" if low >= target else "missed" if high < target else "unclear"
        return {"value": passed / total, "low": low, "high": high, "passed": passed, "total": total, "verdict": verdict}
    old, new, n = criterion["old"], criterion["new"], criterion["n"]
    gap = new - old
    half = Z * sqrt(old * (1 - old) / n + new * (1 - new) / n)
    verdict = "met" if abs(gap) + half <= target else "missed" if abs(gap) - half > target else "unclear"
    return {"value": gap, "low": gap - half, "high": gap + half, "old": old, "new": new, "total": n, "verdict": verdict}


def recommend(verdicts):
    if "missed" in verdicts:
        return "stop"
    return "hold" if "unclear" in verdicts else "go"


def plan_hash(workstream):
    plan = [[c["key"], c["kind"], c["target"]] for c in workstream["criteria"]]
    return hashlib.sha256(json.dumps([workstream["id"], LOCKED_ON, plan]).encode()).hexdigest()[:12]


def evaluate(workstream, trial=None):
    trial = trial or {}
    rows, causes = [], Counter()
    for c in workstream["criteria"]:
        row = {"key": c["key"], "label": c["label"], "kind": c["kind"], "target": c["target"]}
        row.update(judge(c, c["target"]))
        moved = trial.get(c["key"])
        if moved is not None and abs(moved - c["target"]) > 1e-9:
            row["trial"] = {"target": moved, "verdict": judge(c, moved)["verdict"]}
        failed = [i for i in c.get("items", []) if not i["ok"]]
        causes.update(i["cause"] for i in failed)
        row["failures"] = [{"id": i["id"], "cause": i["cause"]} for i in failed]
        rows.append(row)
    keep = ("id", "name", "tool", "budget", "spent", "inference_month")
    return {
        **{k: workstream[k] for k in keep},
        "criteria": rows,
        "causes": causes.most_common(),
        "recommended": recommend([r["verdict"] for r in rows]),
        "plan_hash": plan_hash(workstream),
    }


def portfolio():
    return {"locked_on": LOCKED_ON, "evaluated_on": EVALUATED_ON, "workstreams": [evaluate(w) for w in WORKSTREAMS]}


class Refused(ValueError):
    pass


def review(decisions):
    """`decisions` maps a workstream id to {call, reason, to}. Returns the money moves and the funder report."""
    results = {w["id"]: evaluate(w) for w in WORKSTREAMS}
    for wid, d in decisions.items():
        if wid not in results or d.get("call") not in CALLS:
            raise Refused("Unknown workstream or decision.")
        r = results[wid]
        name = r["name"]
        if d["call"] != r["recommended"] and len(d.get("reason", "").strip()) < 15:
            raise Refused(f"{name}: the evidence says {r['recommended']}. Write why you decide otherwise (15+ characters).")
        if d["call"] == "stop":
            to = d.get("to")
            if to not in results or to == wid or decisions.get(to, {}).get("call") == "stop":
                raise Refused(f"{name}: choose a workstream that is not stopped to receive the unspent funding.")
    money = {w["id"]: w["budget"] for w in WORKSTREAMS}
    moves = []
    for wid, d in decisions.items():
        if d["call"] == "stop":
            amount = results[wid]["budget"] - results[wid]["spent"]
            money[wid] -= amount
            money[d["to"]] += amount
            moves.append({"from": wid, "to": d["to"], "amount": amount})
    return {
        "money": money,
        "moves": moves,
        "total": sum(money.values()),
        "inference_month": sum(
            r["inference_month"] for wid, r in results.items() if decisions.get(wid, {}).get("call") != "stop"
        ),
        "report": report(results, decisions, moves),
    }


def _result_line(c):
    if c["kind"] == "gap":
        return (
            f"- {c['label']}: face to face {c['old']:.1%}, new method {c['new']:.1%}, difference "
            f"{c['value'] * 100:+.1f} points (allowed {c['target'] * 100:.0f}). {c['verdict'].capitalize()}."
        )
    return (
        f"- {c['label']}: {c['passed']} of {c['total']} ({c['value']:.1%}, 95% interval {c['low']:.1%} to "
        f"{c['high']:.1%}; target {c['target']:.0%}). {c['verdict'].capitalize()}."
    )


def report(results, decisions, moves):
    """Stopped work comes first: a funder should not have to look for the negative results."""
    lines = [
        "# Stage-gate review: report to the funder",
        "",
        f"Thresholds locked {LOCKED_ON}. Evaluation run {EVALUATED_ON}. All figures are invented sample data.",
    ]
    for call, title in (("stop", "Stopped"), ("hold", "Held"), ("go", "Continuing")):
        for wid, d in decisions.items():
            if d["call"] != call:
                continue
            r = results[wid]
            lines += ["", f"## {title}: {r['name']}", "", f"Plan {r['plan_hash']}. The evidence says: {r['recommended']}."]
            lines += [_result_line(c) for c in r["criteria"]]
            if r["causes"]:
                lines.append("What we learned: " + "; ".join(f"{cause.lower()} ({n})" for cause, n in r["causes"]) + ".")
            if d.get("reason", "").strip():
                lines.append("Reviewer's reason: " + d["reason"].strip())
            for m in moves:
                if m["from"] == wid:
                    lines.append(f"Unspent ${m['amount']:,} moves to {results[m['to']]['name']}.")
    waiting = [r["name"] for wid, r in results.items() if wid not in decisions]
    if waiting:
        lines += ["", "## Not yet reviewed", ""] + [f"- {n}" for n in waiting]
    return "\n".join(lines) + "\n"
