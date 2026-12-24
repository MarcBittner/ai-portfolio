"""Redaction, client-scoped retrieval, triage rules, the pilot scorecard and the roadmap.
Code decides where a ticket goes; a model only offers a second opinion on the queue."""

from __future__ import annotations

import math
import re

from .data import CLIENTS, KB, TICKETS, USE_CASES

QUEUES = ("access", "security", "network", "email", "endpoint", "billing")
HUMAN_QUEUES = ("access", "security")
PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
    ("phone", re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("record number", re.compile(r"\b(?:MRN\s*|account\s*)?\d{6,}\b", re.I)),
]
URGENT = ("stolen", "suspicious", "gift", "ransomware", "nobody can", "clicked a link")
BLOCKED_WORK = ("cannot", "will not", "locked", "stopped", "blue screen", "no quotes", "in an hour")


def redact(text: str, client: str) -> tuple[str, list[str]]:
    found = []
    for label, pat in PATTERNS:
        text, n = pat.subn(f"[{label}]", text)
        found += [label] * n
    for full in CLIENTS[client]["contacts"]:
        for part in (full, full.split()[-1]):
            text, n = re.subn(rf"\b{re.escape(part)}\b", "[contact]", text)
            found += ["contact"] * n
    text, n = re.subn(r"\b(Patient|Member)\s+[A-Z][a-z]+\s+[A-Z][a-z]+", r"\1 [name]", text)
    return text, found + ["name"] * n


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower().replace("wi-fi", "wifi")))


def retrieve(text: str, client: str) -> list[dict]:
    got = words(text)
    hits = []
    for ref, owner, queue, title, keys in KB:
        if owner not in (None, client):
            continue
        matched = sorted(got & set(keys.split()))
        if matched:
            hits.append({"id": ref, "queue": queue, "title": title, "matched": matched, "scope": "this client only" if owner else "shared"})
    return sorted(hits, key=lambda h: (-len(h["matched"]), h["scope"] == "shared", h["id"]))


def priority(text: str, queue: str | None) -> str:
    low = text.lower()
    if any(w in low for w in URGENT):
        return "P1"
    if queue == "billing":
        return "P4"
    return "P2" if any(w in low for w in BLOCKED_WORK) else "P3"


def triage(text: str, client: str) -> dict:
    safe, removed = redact(text, client)
    hits = retrieve(safe, client)
    scores = {q: 0 for q in QUEUES}
    for h in hits:
        scores[h["queue"]] = max(scores[h["queue"]], len(h["matched"]))
    if scores["security"]:
        queue, clear = "security", True
    else:
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        queue = ranked[0][0] if ranked[0][1] else None
        clear = ranked[0][1] > ranked[1][1]
    pri = priority(safe, queue)
    holds = []
    if queue is None:
        holds.append("No knowledge article matched.")
    elif not clear:
        holds.append("Two queues matched equally.")
    if queue in HUMAN_QUEUES:
        holds.append(f"{queue.title()} tickets always go to a technician.")
    if pri == "P1":
        holds.append("P1 always goes to a technician.")
    return {"redacted": safe, "removed": removed, "articles": hits[:3], "queue": queue, "priority": pri,
            "action": "technician" if holds else "auto-route", "holds": holds}


def pilot() -> dict:
    rows = []
    for tid, client, text, queue, pri, secrets in TICKETS:
        r = triage(text, client)
        leaked = [s for s in secrets if s in r["redacted"]]
        rows.append({"id": tid, "client": CLIENTS[client]["name"], "sector": CLIENTS[client]["sector"], "text": r["redacted"],
                     "queue": r["queue"], "priority": r["priority"], "action": r["action"], "truth": f"{queue} {pri}",
                     "correct": r["queue"] == queue and r["priority"] == pri, "queue_correct": r["queue"] == queue,
                     "leaked": len(leaked), "hosted": CLIENTS[client]["hosted_model"]})
    auto = [r for r in rows if r["action"] == "auto-route"]
    right = sum(r["correct"] for r in auto)
    wrong_queue = sum(not r["queue_correct"] for r in auto)
    exposed = sum(r["leaked"] for r in rows if r["hosted"])
    precision = right / len(auto) if auto else 0.0
    gates = [
        {"name": "Right queue and priority on auto-routed tickets, at least 95%", "value": f"{right} of {len(auto)}", "passed": precision >= 0.95},
        {"name": "No auto-routed ticket in the wrong queue", "value": str(wrong_queue), "passed": bool(auto) and wrong_queue == 0},
        {"name": "No identifier left in text a hosted model may see", "value": f"{exposed} left", "passed": exposed == 0},
    ]
    if all(g["passed"] for g in gates):
        verdict = "Expand: auto-route for all three clients."
    elif precision >= 0.8 and exposed == 0:
        verdict = "Hold: keep a technician confirming every route."
    else:
        verdict = "Do not expand yet: fix the failed checks, then run the pilot again."
    return {"rows": rows, "tickets": len(rows), "auto": len(auto), "auto_right": right,
            "queue_right": sum(r["queue_correct"] for r in rows), "gates": gates, "verdict": verdict,
            "measured_share": round(right / len(rows), 3)}


def roadmap(engineers: int = 2, rate: float = 55.0, measured: bool = False) -> dict:
    share_measured = pilot()["measured_share"]
    cases = []
    for key, dept, name, volume, minutes, share, weeks, ready, data in USE_CASES:
        used = share_measured if measured and key == "triage" else share
        hours = volume * minutes * used * 12 / 60
        value = hours * rate
        cases.append({"key": key, "department": dept, "name": name, "share": used, "measured": measured and key == "triage",
                      "hours": round(hours), "value": round(value), "weeks": weeks, "ready": ready, "data": data,
                      "score": round(value / weeks * ready / 3)})
    cases.sort(key=lambda c: -c["score"])
    # 8 of 13 weeks a quarter go to new builds; the rest goes to running what already shipped
    capacity = engineers * 8
    quarter, used_weeks = 1, 0
    for c in cases:
        if c["ready"] == 1:
            c["phase"], c["note"] = "Later", "Data is not ready."
            continue
        if used_weeks + c["weeks"] > capacity and used_weeks:
            quarter, used_weeks = quarter + math.ceil(used_weeks / capacity), 0
        c["phase"] = f"Quarter {quarter}" if quarter <= 4 else "Later"
        c["note"] = "Needs the client data rules first." if c["data"] == "client" else "Internal data."
        used_weeks += c["weeks"]
    return {"cases": cases, "capacity": capacity, "rate": rate, "engineers": engineers,
            "planned_value": sum(c["value"] for c in cases if c["phase"] != "Later")}
