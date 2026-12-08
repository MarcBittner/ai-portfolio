"""Pricing-change impact brief. Code computes who pays what more; the model writes the summary and
code rejects it if it names an unaffected tenant, a wrong number or a missing date."""
from __future__ import annotations

import re

from usage_recon import billing, llm
from usage_recon.data import METRIC_NAME, METRICS, PLANS, PRICE_CHANGE, TENANTS


def impact() -> list[dict]:
    rows = []
    for t, info in TENANTS.items():
        plan = billing.segments(t)[-1][0]
        u = billing.expected(t)["usage"]
        old = new = 0
        for m in METRICS:
            incl, rate = PLANS[plan][m]
            over = max(0, u[m] - incl)
            old += over * rate
            new += over * PRICE_CHANGE.get(plan, {}).get(m, rate)
        rows.append({"tenant": t, "name": info["name"], "plan": plan, "delta": new - old,
                     "old": old, "new": new})
    return rows


def affected() -> list[dict]:
    return [r for r in impact() if r["delta"] > 0]


def changes() -> list[str]:
    return [f"{plan} {METRIC_NAME[m]} over allowance: {billing.dollars(PLANS[plan][m][1])} to {billing.dollars(v)}"
            for plan, d in PRICE_CHANGE.items() if plan in PLANS for m, v in d.items()]


def facts_text() -> str:
    aff = affected()
    return (f"Effective {PRICE_CHANGE['effective']}. Changes: " + "; ".join(changes()) + ". "
            f"{len(aff)} of {len(TENANTS)} tenants pay more on October usage: "
            + "; ".join(f"{a['name']} +{billing.dollars(a['delta'])} a month" for a in aff) + ".")


def validate(text: str) -> list[str]:
    aff = {a["name"] for a in affected()}
    probs = [f"names {i['name']}, whose bill does not change" for i in TENANTS.values()
             if i["name"] in text and i["name"] not in aff]
    allowed = {n for n in re.findall(r"\d+", facts_text().replace(",", ""))}
    allowed |= {str(a["delta"] // 100) for a in affected()} | {"1", "2026"}
    bare = text.replace(",", "")
    probs += [f"states {n}, which is not in the computed facts"
              for n in sorted(set(re.findall(r"\d+", bare)) - allowed)]
    if not re.search(r"december 1\b|2026-12-01|1 december", text.lower()):
        probs.append("does not state the effective date")
    probs += [f"overclaims with '{w}'" for w in ("guarantee", "definitely", "always", "never") if w in text.lower()]
    return probs


def template() -> str:
    aff = affected()
    names = ", ".join(f"{a['name']} (+{billing.dollars(a['delta'])} a month)" for a in aff)
    return (f"From December 1, 2026 overage rates rise on the Team and Business plans. On October usage "
            f"{len(aff)} of {len(TENANTS)} tenants pay more: {names}. The rest see no change.")


def draft(visitor: str = "", model: bool = True) -> dict:
    fb = template()
    base = {"effective": PRICE_CHANGE["effective"], "changes": changes(), "affected": affected(),
            "unaffected": [r["name"] for r in impact() if r["delta"] <= 0]}
    if not model:
        return {**base, "summary": {"text": fb, "tier": "offline", "label": "deterministic template"}, "problems": []}
    out = llm.chat("You write the opening of an internal pricing-change impact brief for finance and customer "
                   "success: two plain sentences, state the effective date as December 1, 2026, name only the "
                   "tenants listed, use only the amounts given.", facts_text(), fb, visitor, max_tokens=120)
    probs = validate(out["text"])
    if probs:
        out = {"text": fb, "tier": "offline", "label": "deterministic template (model draft rejected: " + probs[0] + ")"}
    return {**base, "summary": out, "problems": probs}
