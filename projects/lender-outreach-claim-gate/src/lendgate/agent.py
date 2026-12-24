"""One lead message through the agent: opt-out, eligibility, draft, claim check, then a person."""
from __future__ import annotations

import re
import time

from . import claims, llm, offer
from .data import LENDER

STOP_LINE = "Reply STOP to opt out."


def template(lead: dict, sheet: dict, matched: dict, message: str = "") -> str:
    honest = "No one can guarantee approval before underwriting reads your file. " if re.search(r"guarantee|pre-?approved", message.lower()) else ""
    name = lead["contact"]
    if matched["product"] is None:
        return (f"Hi {name}, thanks for asking. We don't have a product that fits {lead['business']} yet, so I won't waste your time with an application. "
                f"I'm happy to check back once you've been open longer. {STOP_LINE}")
    p = sheet[matched["product"]]
    price = f"{p['apr'][0]}% to {p['apr'][1]}% APR" if p["apr"] else f"a factor rate of {p['factor'][0]} to {p['factor'][1]}"
    return (f"Hi {name}, {honest}{'Based' if honest else 'based'} on what you've told us, {lead['business']} can apply for a {p['name']} of up to ${matched['amount']:,}. "
            f"Pricing is {price}, with a {p['fee_pct']}% origination fee. If underwriting approves it, funds arrive in about {p['funding_days']} business days. "
            f"Do you have 10 minutes this week? {STOP_LINE}")


def facts(lead: dict, sheet: dict, matched: dict) -> str:
    if matched["product"] is None:
        return "No product fits this business. Do not offer money. Say so kindly."
    p = sheet[matched["product"]]
    price = f"APR {p['apr'][0]}% to {p['apr'][1]}%" if p["apr"] else f"factor rate {p['factor'][0]} to {p['factor'][1]} (never a percentage rate)"
    return f"Product: {p['name']}. Amount: up to ${matched['amount']:,}. Price: {price}. Fee: {p['fee_pct']}%. Funding: {p['funding_days']} business days after approval."


def quotes_price(text: str, sheet: dict, matched: dict) -> bool:
    if matched["product"] is None:
        return True
    p = sheet[matched["product"]]
    low, high = p["apr"] or p["factor"]
    return all(re.search(rf"(?<![\d.]){re.escape(str(v))}(?!\d)", text) for v in (low, high))


SYSTEM = (f"You write short sales replies for {LENDER}, a small business lender. Use only the facts given. Never promise approval. "
          f"Always state the price range. At most 3 sentences, then end with exactly: {STOP_LINE}")


def run(lead: dict, message: str, sheet: dict, visitor: str = "", use_model: bool = True) -> dict:
    trace: list[dict] = []
    start = time.perf_counter()

    def step(name: str, detail: str) -> None:
        trace.append({"step": name, "detail": detail, "ms": round((time.perf_counter() - start) * 1000)})

    matched = offer.match(lead, sheet)
    if lead["opted_out"] or offer.wants_out(message):
        step("read the message", "asks us to stop")
        step("decide", "opt-out recorded, nothing is written")
        return {"status": "opted out", "reply": "", "source": "no message is written to someone who asked us to stop", "matched": matched,
                "checks": [], "rejected_draft": None, "rejected_because": [], "trace": trace}
    step("check eligibility", "; ".join(matched["why"]))

    draft, rejected, because, reply, limited = template(lead, sheet, matched, message), None, [], None, False
    if use_model:
        try:
            reply = llm.chat(SYSTEM, f"Facts: {facts(lead, sheet, matched)}\nContact: {lead['contact']} at {lead['business']}\nTheir message: {message}", visitor, 130)
        except llm.LimitReached:
            limited = True
    if reply and reply.text and len(reply.text) <= 700:
        bad = claims.failures(reply.text, lead, sheet, matched)
        problems = [p for c in bad for p in c["problems"]]
        if not bad and not quotes_price(reply.text, sheet, matched):
            problems.append("leaves out the price on the offer sheet")
        if problems:
            rejected, because = reply.text, problems
            source = llm.source_label(reply, used_fallback=True)
            step("model draft", "rejected: " + ("fails a claim check" if bad else "leaves out the price"))
        else:
            draft, source = reply.text, llm.source_label(reply)
            step("model draft", "every claim checks out")
    else:
        source = "offline rules (model rate limit reached)" if limited else llm.source_label(None)
        step("draft", source)

    checks = claims.check(draft, lead, sheet, matched)
    step("claim checks", f"{sum(c['ok'] for c in checks)}/{len(checks)} passed")
    step("decide", "waits for a person")
    return {"status": "waiting for approval", "reply": draft, "source": source, "matched": matched, "checks": checks,
            "rejected_draft": rejected, "rejected_because": because, "trace": trace}
