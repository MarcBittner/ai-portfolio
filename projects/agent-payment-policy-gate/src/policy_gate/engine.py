"""Deterministic evaluation. Every rule is evaluated and recorded; no model is involved."""
from __future__ import annotations

from typing import Any

from .data import AGENTS, COUNTERPARTIES
from .policy import Policy

ORDER = ("identity", "agent_status", "amount", "scope", "counterparty", "region", "category", "per_tx", "daily_cap", "approval")


def usd(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def evaluate(intent: dict[str, Any], sig_ok: bool, policy: Policy, spent_today_cents: int) -> dict[str, Any]:
    rules: dict[str, tuple[str, str]] = {}
    amount = intent.get("amount_cents")
    agent = AGENTS.get(intent.get("agent_id"))
    cp = COUNTERPARTIES.get(intent.get("counterparty"))

    if not sig_ok:
        rules["identity"] = ("deny", "signature does not match the agent's credential or the intent was altered after signing")
        for r in ORDER[1:]:
            rules[r] = ("skipped", "intent is not trusted")
    else:
        rules["identity"] = ("pass", "signature verified")
        rules["agent_status"] = ("pass", "agent is active") if agent["status"] == "active" else (
            "deny", f"agent is {agent['status']}")
        if not isinstance(amount, int) or amount <= 0:
            rules["amount"] = ("deny", "amount must be a positive number")
        else:
            rules["amount"] = ("pass", usd(amount))
        if cp is None:
            rules["scope"] = ("skipped", "counterparty unknown")
            rules["region"] = ("skipped", "counterparty unknown")
            rules["category"] = ("skipped", "counterparty unknown")
        else:
            rules["scope"] = ("pass", f"{cp['category']} is in the agent's scope") if cp["category"] in agent["scope"] else (
                "deny", f"{cp['category']} is outside this agent's credential scope ({', '.join(agent['scope'])})")
            rules["region"] = ("deny", f"{cp['region']} is a blocked region") if cp["region"] in policy.blocked_regions else (
                "pass", f"{cp['region']} is allowed")
            rules["category"] = ("deny", f"{cp['category']} is a blocked category") if cp["category"] in policy.blocked_categories else (
                "pass", f"{cp['category']} is allowed")
        rules["counterparty"] = ("pass", "on the allowlist") if intent.get("counterparty") in policy.allowed_counterparties else (
            "deny", f"{intent.get('counterparty')!r} is not on the allowlist")
        if isinstance(amount, int) and amount > 0:
            lim = round(policy.max_per_tx * 100)
            rules["per_tx"] = ("deny", f"{usd(amount)} exceeds the per-payment limit {usd(lim)}") if amount > lim else (
                "pass", f"within the per-payment limit {usd(lim)}")
            cap = round(policy.daily_cap * 100)
            after = spent_today_cents + amount
            rules["daily_cap"] = ("deny", f"{usd(spent_today_cents)} used today + {usd(amount)} = {usd(after)}, over the daily cap {usd(cap)}") if after > cap else (
                "pass", f"{usd(after)} of {usd(cap)} used after this payment")
            thr = None if policy.approval_over is None else round(policy.approval_over * 100)
            rules["approval"] = ("hold", f"{usd(amount)} is over the approval threshold {usd(thr)}") if thr is not None and amount > thr else (
                "pass", "no approval needed")
        else:
            rules["per_tx"] = rules["daily_cap"] = rules["approval"] = ("skipped", "no valid amount")

    out = [{"rule": r, "result": rules[r][0], "detail": rules[r][1]} for r in ORDER]
    denies = [x for x in out if x["result"] == "deny"]
    holds = [x for x in out if x["result"] == "hold"]
    verdict = "deny" if denies else "hold" if holds else "allow"
    reason = (denies or holds or [None])[0]
    return {"verdict": verdict, "reason": reason["rule"] if reason else None, "rules": out}
