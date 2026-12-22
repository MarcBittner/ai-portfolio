"""Bounded investigator: fixed read-only SQL tools, code decides the action, a model may only explain it."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

ACTIONS = ("allow", "step up", "block")

TOOLS = (
    ("delegation_check", "SELECT actor, delegation FROM events WHERE id = :id"),
    ("account_history", ("SELECT COUNT(*) AS earlier_requests, COUNT(DISTINCT device) AS devices FROM events "
                         "WHERE account = :account AND ts < :ts")),
    ("shared_device", ("SELECT COUNT(DISTINCT account) AS other_accounts FROM events "
                       "WHERE device = :device AND ts < :ts AND account <> :account")),
    ("network_activity", ("SELECT COUNT(*) AS requests_last_day, SUM(fraud = 1 AND confirmed_day <= :day) AS confirmed_fraud "
                          "FROM events WHERE ip = :ip AND ts < :ts AND ts >= :ts - 1440")),
    ("number_range", ("SELECT COUNT(*) AS sends_last_day, ROUND(COALESCE(AVG(completed), 0), 2) AS code_entry_rate "
                      "FROM events WHERE prefix = :prefix AND kind = :kind AND ts < :ts AND ts >= :ts - 1440")),
)

SYSTEM = (
    "You write a case note for a fraud analyst. Reply with one JSON object only: "
    '{"summary": "at most three short sentences"}. Use only the facts given. Do not invent numbers. '
    "The action is already decided; do not argue for another one."
)


def decide(score: float, threshold: float, event: dict) -> str:
    action = "block" if score >= threshold else "step up" if score >= threshold / 2 else "allow"
    if action == "allow" and event["actor"] == "agent" and event["delegation"] != "valid":
        return "step up"
    return action


def gather(db, event: dict) -> list[dict]:
    steps = []
    for name, sql in TOOLS:
        if name == "number_range" and event["kind"] != "sms":
            continue
        row = db.execute(sql, event).fetchone()
        steps.append({"tool": name, "result": {k: row[k] if row[k] is not None else 0 for k in row.keys()}})
    return steps


def template(facts: dict) -> str:
    who = "An AI agent" if facts["actor"] == "agent" else "A person"
    return (
        f"{who} made this {facts['kind']} request and the policy says {facts['action']} "
        f"(score {facts['score']}, block line {facts['block_line']}). "
        f"The network made {facts['requests_last_day']} other requests in the last day, "
        f"{facts['confirmed_fraud']} already confirmed as fraud."
    )


def _ask(facts: dict, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(facts)}],
                         "max_tokens": 220}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    if body.get("x_tier") == "offline":
        raise ValueError("offline tier")
    return body["choices"][0]["message"]["content"], str(body.get("x_label", ""))


def check_summary(text: str, facts: dict) -> str | None:
    """Return the model's summary only when every number is in the facts and no other action is proposed."""
    found = re.search(r"\{.*\}", text, re.S)
    try:
        summary = str(json.loads(found.group(0))["summary"]).strip() if found else ""
    except (ValueError, KeyError, TypeError):
        return None
    allowed = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(facts)))
    if not summary or len(summary) > 600 or set(re.findall(r"\d+(?:\.\d+)?", summary)) - allowed:
        return None
    others = {"allow": r"\b(block|blocked|deny|denied)\b", "block": r"\b(allow|allowed|approve|approved)\b",
              "step up": r"\b(approve|approved|block|blocked)\b"}
    return None if re.search(others[facts["action"]], summary, re.I) else summary


def narrate(facts: dict, region: str, visitor: str, ask=_ask) -> dict:
    fallback = template(facts)
    if region == "EU":
        note = "Written by code. EU data residency: no facts from this case were sent to a model."
        return {"summary": fallback, "source": note}
    if ask is _ask and not os.environ.get("LLM_GATEWAY_URL"):
        return {"summary": fallback, "source": "Written by code: no language model is configured."}
    try:
        text, label = ask(facts, visitor)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return {"summary": fallback, "source": "Written by code: the language model did not answer."}
    summary = check_summary(text, facts)
    if not summary:
        return {"summary": fallback, "source": "Written by code: the model's note failed the fact check and was discarded."}
    return {"summary": summary, "source": f"Written by a language model ({label}) and checked against the facts."}


def investigate(db, lab, event_id: int, threshold: float, visitor: str) -> dict:
    i = event_id - 1
    event = lab.rows[i]
    score = float(lab.scores["model"][i])
    steps = gather(db, event)
    action = decide(score, threshold, event)
    facts = {"kind": event["kind"], "actor": event["actor"], "delegation": event["delegation"], "action": action,
             "score": round(score, 2), "block_line": round(threshold, 2), "failed_logins": event["failed_logins"]}
    for s in steps:
        facts.update(s["result"])
    return {"id": event_id, "action": action, "steps": steps, "untrusted_note": event["note"],
            **narrate(facts, event["region"], visitor)}
