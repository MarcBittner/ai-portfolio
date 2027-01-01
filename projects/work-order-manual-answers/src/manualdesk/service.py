"""One question: search the pages, spend within the limit, get the model's picks, check them, say what is
missing and what changed."""
from __future__ import annotations

import os
from datetime import date

from manualdesk import budget, check, corpus, model, retrieve

REFUSAL = "Not in the manuals: ask the engineer on call"
PARTLY = "Part of this is not in the manuals: ask the engineer on call"
FOUND = "Do this, as the manual says"
CATALOG = corpus.BASE


def found_pages(order, change: str) -> list:
    pages = corpus.page_set(change)
    hits = [retrieve.search(n.query, pages, CATALOG) for n in order.needs]
    if not hits[order.core - 1]:
        return []
    return retrieve.newest(p for found in hits for p in found)


def prompt_for(order, change: str) -> str | None:
    pages = found_pages(order, change)
    return model.prompt(order.question, order.needs, pages) if pages else None


def _why_missing(need_number: int, change: str, base_claims: list) -> str:
    kind, _, number = change.partition(":")
    rested_on = {c["page"] for c in base_claims if c["need"] == need_number}
    if kind == "out" and int(number) in rested_on:
        return f"Page {number} was taken out, and no other page in the set covers this."
    return "No page in the set covers this."


def _note(claim: dict, change: str, base_claims: list) -> str:
    if not change:
        return ""
    before = [c for c in base_claims if c["need"] == claim["need"]]
    kind, _, number = change.partition(":")
    number = int(number)
    same = any(c["page"] == claim["page"] and c["sentence"] == claim["sentence"] for c in before)
    if kind == "new" and claim["page"] == number:
        words = "Same words" if same else "Changed"
        return (f"{words}: the newer revision of page {number} ({corpus.NEWER[number].revised}) "
                "replaced the old one.")
    if same:
        return ""
    if kind == "out" and any(c["page"] == number for c in before):
        return f"Changed: page {number} was taken out."
    return "Changed with the manual set."


def answer(order, change: str, call, base_claims: list | None = None) -> dict:
    """`call` takes the prompt and returns (text, input tokens, output tokens)."""
    base_claims = base_claims or []
    pages = found_pages(order, change)
    by_number = {p.number: p for p in pages}
    claims, dropped, tokens = [], 0, (0, 0)
    if pages:
        reply, *tokens = call(model.prompt(order.question, order.needs, pages))
        claims, dropped = check.verify(check.claims_in(reply), by_number, len(order.needs))
    covered = {c["need"] for c in claims}
    if not pages:
        # Nothing was read, so only what the search itself could not find is reported.
        hits = [retrieve.search(n.query, corpus.page_set(change), CATALOG) for n in order.needs]
        covered = {i for i, found in enumerate(hits, 1) if found and i != order.core}
    refused = order.core not in covered
    missing = [
        {"what": n.what, "why": _why_missing(i, change, base_claims)}
        for i, n in enumerate(order.needs, 1) if i not in covered
    ]
    steps = [
        {**c, "what": order.needs[c["need"] - 1].what, "revised": by_number[c["page"]].revised,
         "note": _note(c, change, base_claims)}
        for c in sorted(claims, key=lambda c: c["need"])
    ]
    shown = sorted({s["page"] for s in steps})
    return {
        "headline": REFUSAL if refused else PARTLY if missing else FOUND,
        "refused": refused,
        "steps": steps,
        "missing": missing,
        "dropped": dropped,
        "pages": [
            {"number": n, "revised": by_number[n].revised, "title": by_number[n].title,
             "sentences": [
                 {"text": s, "marked": any(c["page"] == n and c["sentence"] == s for c in claims)}
                 for s in corpus.sentences(by_number[n])
             ]}
            for n in shown
        ],
        "model_called": bool(pages),
        "tokens": {"input": tokens[0], "output": tokens[1]},
        "stopped": False,
    }


class Desk:
    def __init__(self):
        self.budget = budget.Ledger()
        self.live_today = budget.Ledger()  # all visitors together, so a new cookie buys no more live calls


def _replay(order, change: str, text: str) -> tuple[str, str, int, int]:
    saved = model.recorded(text)
    if saved:
        return "recorded", saved["reply"], saved["input_tokens"], saved["output_tokens"]
    return "rule", model.by_rule(order.needs, found_pages(order, change)), 0, 0


def _baseline(order) -> list:
    text = prompt_for(order, "")
    if not text:
        return []
    pages = {p.number: p for p in found_pages(order, "")}
    return check.verify(check.claims_in(_replay(order, "", text)[1]), pages, len(order.needs))[0]


def ask(desk: Desk, visitor: str, number: int, change: str, limit: float, spy=None) -> dict:
    order = next(o for o in corpus.ORDERS if o.number == number)
    text = prompt_for(order, change)
    source, reply, cost = "none", None, 0.0
    if text:
        source, *saved = _replay(order, change, text)
        day, ceiling = date.today().isoformat(), model.live_ceiling(text)
        use_live = bool(model.gateway()) and desk.live_today.reserve(
            day, ceiling, float(os.environ.get("LLM_DAY_CAP_USD", "1")))
        reserve = ceiling if use_live else budget.cost(saved[1], saved[2])
        if not desk.budget.reserve(visitor, reserve, limit):
            if use_live:
                desk.live_today.settle(day, ceiling, 0)
            return {"stopped": True, "needed": reserve, "spent": desk.budget.spent(visitor), "limit": limit,
                    "headline": "Stopped by the spending limit: no model was called"}
        if spy:
            spy(text)
        reply, cost = saved, reserve
        if use_live:
            try:
                reply = model.live(text)
                source, cost = "live", budget.cost(reply[1], reply[2])
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                cost = budget.cost(saved[1], saved[2])
            desk.budget.settle(visitor, reserve, cost)
            desk.live_today.settle(day, ceiling, cost)
    out = answer(order, change, lambda _: tuple(reply), _baseline(order))
    return {**out, "source": source, "cost": cost, "spent": desk.budget.spent(visitor), "limit": limit}
