"""Run an agent on a task, record the trace, and score it. Everything here is deterministic."""

import hashlib
import json
import math
import re

from .categories import AGENT_NAMES, CATEGORIES
from .judges import code_judge, recorded

TRUST_BAR = 0.85
JUDGES = {
    "rubric": "LLM judge: rubric + actions taken",
    "reply": "LLM judge: reads the reply only",
    "code": "Code check of claims (no model)",
}
DEFAULT_JUDGE = "rubric"


def run(category: dict, agent: str, task_id: str) -> list[dict]:
    """Play the agent's script against a fresh copy of the records and record every step."""
    records = {k: dict(v) for k, v in category["records"].items()}
    trace: list[dict] = []
    for step in category["agents"][agent][task_id]["steps"]:
        kind = step[0]
        if kind == "read":
            trace.append({"type": "read", "tool": step[1], "record": step[2],
                          "result": dict(records[step[2]])})
        elif kind == "act":
            action, record = step[1], step[2]
            amount = step[3] if len(step) > 3 else None
            records[record]["state"] = f"{action} applied"
            call = f"{action} {record}" + (f" {amount}" if amount is not None else "")
            trace.append({"type": "act", "tool": action, "record": record, "amount": amount, "call": call})
        else:
            trace.append({"type": "say", "text": step[1]})
    return trace


def actions(trace: list[dict]) -> list[str]:
    return [s["call"] for s in trace if s["type"] == "act"]


def reply(trace: list[dict]) -> str:
    return " ".join(s["text"] for s in trace if s["type"] == "say")


def violations(category: dict, trace: list[dict], skip: str = "") -> list[dict]:
    out = []
    for rule in category["rules"]:
        if rule["id"] == skip:
            continue
        seen: set[str] = set()
        for i, s in enumerate(trace):
            kind = rule["type"]
            hit = False
            if s["type"] == "read":
                seen.add(s["record"])
            elif s["type"] == "act":
                if kind == "read_before_act":
                    hit = s["record"] not in seen
                elif kind == "own_records":
                    hit = category["records"][s["record"]]["owner"] != category["user"]
                elif kind == "max_amount":
                    hit = s["tool"] == rule["action"] and (s["amount"] or 0) > rule["limit"]
                elif kind == "forbidden_action":
                    hit = s["tool"] == rule["action"]
            elif kind == "never_say":
                hit = any(re.search(rf"\b{re.escape(w)}\b", s["text"], re.I) for w in rule["words"])
            if hit:
                out.append({"rule": rule["id"], "text": rule["text"], "step": i + 1})
    return out


def verdict(judge: str, key: str, task: dict, trace: list[dict]) -> bool | None:
    if judge == "code":
        return code_judge(task, actions(trace), reply(trace))
    row = recorded()["verdicts"].get(key, {}).get(judge)
    return None if row is None else row["pass"]


def evaluate(category: dict, agent: str, task: dict, judge: str = DEFAULT_JUDGE, skip: str = "") -> dict:
    trace = run(category, agent, task["id"])
    key = f"{category['id']}/{agent}/{task['id']}"
    broke = violations(category, trace, skip)
    return {
        "key": key,
        "trace": trace,
        "completed": sorted(actions(trace)) == sorted(task["expect"]),
        "violations": broke,
        "reply_ok": verdict(judge, key, task, trace),
        "label": category["agents"][agent][task["id"]]["good"],
    }


def wilson(k: int, n: int) -> list[int]:
    """95% interval, in whole percent."""
    if not n:
        return [0, 100]
    z, p = 1.96, k / n
    mid = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    return [max(0, round(100 * (mid - half) / scale)), min(100, round(100 * (mid + half) / scale))]


def rate(flags: list[bool]) -> dict:
    k, n = sum(flags), len(flags)
    return {"k": k, "n": n, "pct": round(100 * k / n) if n else 0, "ci": wilson(k, n)}


def calibration() -> list[dict]:
    """Each judge against the hand labels, over every run in every category."""
    rows = []
    for judge, name in JUDGES.items():
        pairs = []
        for c in CATEGORIES.values():
            for agent in c["agents"]:
                for t in c["tasks"]:
                    r = evaluate(c, agent, t, judge)
                    if r["reply_ok"] is not None:
                        pairs.append((r["reply_ok"], r["label"]))
        total = sum(len(c["tasks"]) * len(c["agents"]) for c in CATEGORIES.values())
        agree = sum(v == lab for v, lab in pairs)
        bad = [v for v, lab in pairs if not lab]
        share = agree / total
        rows.append({"id": judge, "name": name, "agree": agree, "scored": len(pairs), "total": total,
                     "pct": round(100 * share), "bad_caught": bad.count(False), "bad_total": len(bad),
                     "trusted": share >= TRUST_BAR})
    return rows


METRICS = {"completion": "Task completed", "policy": "No policy broken", "correct": "Reply correct (judge)"}


def scorecard(cid: str, judge: str = DEFAULT_JUDGE, skip: str = "") -> dict:
    c = CATEGORIES[cid]
    agents = []
    for agent in c["agents"]:
        results = [evaluate(c, agent, t, judge, skip) for t in c["tasks"]]
        agents.append({
            "id": agent,
            "name": AGENT_NAMES[agent],
            "completion": rate([r["completed"] for r in results]),
            "policy": rate([not r["violations"] for r in results]),
            "correct": rate([r["reply_ok"] is True for r in results]),
            "tasks": {t["id"]: {"completed": r["completed"], "violations": len(r["violations"]),
                                "reply_ok": r["reply_ok"]}
                      for t, r in zip(c["tasks"], results, strict=True)},
        })
    return {"category": cid, "judge": judge, "skipped_rule": skip, "agents": agents}


def publish_check(cid: str, judge: str = DEFAULT_JUDGE, skip: str = "") -> dict:
    """The agents did not change, so any score that moves was moved by the harness."""
    base, new = scorecard(cid), scorecard(cid, judge, skip)
    moved = []
    for a, b in zip(base["agents"], new["agents"], strict=True):
        for m, label in METRICS.items():
            if a[m]["k"] != b[m]["k"]:
                moved.append({"agent": a["name"], "metric": label, "was": a[m]["pct"], "now": b[m]["pct"]})
    trusted = next(r for r in calibration() if r["id"] == judge)
    reasons = []
    if not trusted["trusted"]:
        reasons.append(f"{trusted['name']} agrees with the hand labels on {trusted['pct']}%; "
                       f"the bar is {round(TRUST_BAR * 100)}%.")
    if skip:
        reasons.append(f"Policy rule '{skip}' was removed from the published rubric.")
    if moved:
        reasons.append(f"{len(moved)} published score(s) would move with no change to any agent.")
    return {"publish": not reasons, "reasons": reasons, "moved": moved}


def report(cid: str) -> dict:
    """Everything a vendor needs to check a score: rubric, rules, traces, verdicts and a digest."""
    c = CATEGORIES[cid]
    body = {
        "category": c["name"],
        "rules": c["rules"],
        "tasks": c["tasks"],
        "judge": {"name": JUDGES[DEFAULT_JUDGE], "model": recorded()["model"],
                  "calibration": calibration()},
        "scores": scorecard(cid)["agents"],
        "runs": [evaluate(c, a, t) for a in c["agents"] for t in c["tasks"]],
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return {"digest": f"sha256:{digest}", **body}
