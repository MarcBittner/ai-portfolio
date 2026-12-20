"""Support-desk agent: classify, look up the account in the gold view, resolve with a template or escalate to the account owner. Every run writes an audit row."""

import hashlib
import re
import sqlite3
import time

VERSION = "rules-v1"
RULES = {
    "password_reset": {"password", "login", "locked", "reset", "sign"},
    "refund_status": {"refund", "charged", "money"},
    "invoice_question": {"invoice", "statement", "billing", "receipt"},
    "attribution_mismatch": {"attribution", "conversions", "mismatch", "postback", "tracking", "reconcile"},
}
PAYOUT_RULE = {"partner_payout": {"payout", "commission", "rev"}}
WEIGHT = {"partner_payout": 2}
REPLY = {
    "password_reset": "We have sent a reset link to the address on file.",
    "refund_status": "Your refund is queued; refunds settle in 5 business days.",
    "invoice_question": "The invoice copy is attached to your account page.",
    "attribution_mismatch": "We are re-running attribution for the window and will send the diff.",
    "partner_payout": "Your payout is scheduled in the next partner payment run.",
}
USD_PER_1K_TOKENS = 0.0006


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def vocabulary(rules: dict) -> set[str]:
    return set().union(*rules.values())


def classify(text: str, rules: dict) -> tuple[str | None, float]:
    w = words(text)
    scores = {c: len(k & w) * WEIGHT.get(c, 1) for c, k in rules.items()}
    best = max(scores, key=lambda c: scores[c])
    if scores[best] == 0:
        return None, 0.0
    return best, round(scores[best] / (sum(scores.values()) or 1), 2)


def run(db: sqlite3.Connection, ticket: dict, rules: dict) -> dict:
    t0 = time.perf_counter()
    cat, conf = classify(ticket["text"], rules)
    acct = db.execute("SELECT plan, owner_email, overdue_amount FROM gold.account_health WHERE account_id=?", (ticket["account_id"],)).fetchone()
    tools = ["classify", "gold.account_health lookup"]
    if cat is None or acct is None or conf < 0.5:
        decision, reply = "escalate", ""
        owner = acct["owner_email"] if acct else "triage queue"
    else:
        decision, reply, owner = "resolve", REPLY[cat], acct["owner_email"]
        tools.append("reply template")
    tokens = (len(ticket["text"]) + len(reply)) // 4 + 40
    return {
        "run_id": "r-" + hashlib.sha256(f"{ticket['ticket_id']}|{VERSION}|{sorted(rules)}".encode()).hexdigest()[:10],
        "ticket_id": ticket["ticket_id"], "agent_version": VERSION + ("+payout" if "partner_payout" in rules else ""),
        "input_sha": hashlib.sha256(ticket["text"].encode()).hexdigest()[:10], "category": cat, "confidence": conf,
        "decision": decision, "tools": tools, "owner": owner, "reply": reply,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 3), "tokens_est": tokens,
        "cost_usd_est": round(tokens / 1000 * USD_PER_1K_TOKENS, 6),
    }


def outcome(rules: dict, ticket: dict, r: dict) -> str:
    """correct: resolved right, or escalated a category the agent does not cover. missed: escalated a covered one. wrong: resolved with the wrong answer."""
    truth = ticket["true_category"]
    if r["decision"] == "resolve":
        return "correct" if r["category"] == truth else "wrong"
    return "correct" if truth not in rules else "missed"
