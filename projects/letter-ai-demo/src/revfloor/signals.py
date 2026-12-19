"""Deal health: rules read the call snippets and contact facts and return signals with the sentence behind each."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .data import COMPETITORS, Deal, Snippet

BASE = 62


@dataclass
class Signal:
    kind: str
    tone: str
    label: str
    points: int
    cites: list[str]
    detail: str


_BUDGET = re.compile(r"push back|cost is the question|price is lower|percent lower|budget exists|on price|too expensive", re.I)
_SECURITY = re.compile(r"security (review|questionnaire)|soc 2|penetration", re.I)
_DATED = re.compile(r"end of the quarter|quarter ends|go live|before the (board|regulator|january)|deadline", re.I)
_POSITIVE = re.compile(r"excited|love|signed off|approved|ready to move|handled .* better", re.I)
_PILOT = re.compile(r"\bpilot\b", re.I)


def _buyer(deal: Deal) -> list[Snippet]:
    return [s for s in deal.snippets if s.side == "buyer"]


def _find(snips: list[Snippet], rx: re.Pattern[str]) -> list[str]:
    return [s.id for s in snips if rx.search(s.text)]


def signals_for(deal: Deal) -> list[Signal]:
    out: list[Signal] = []
    buyer = _buyer(deal)

    eb = [c for c in deal.contacts if c.role == "Economic buyer"]
    if not any(c.engaged for c in eb):
        if eb:
            out.append(Signal("no_economic_buyer", "risk", "Economic buyer not engaged", -12, [],
                              f"{eb[0].name} owns the budget; last contact {eb[0].last_touch_days} days ago. Nobody has spoken with them on a call."))
        else:
            out.append(Signal("no_economic_buyer", "risk", "Economic buyer not engaged", -12, [],
                              "No one with budget authority is on the deal yet."))
    champs = [c for c in deal.contacts if c.role == "Champion"]
    quiet = [c for c in champs if c.last_touch_days >= 10]
    if quiet:
        c = quiet[0]
        cites = [s.id for s in buyer if s.speaker == c.name][-1:]
        out.append(Signal("champion_quiet", "risk", "Champion has gone quiet", -10, cites,
                          f"{c.name} has not been in touch for {c.last_touch_days} days."))
    if not champs:
        out.append(Signal("no_champion", "risk", "No champion identified", -10, [],
                          "Only one evaluator is engaged and nobody is advocating inside the account."))
    if not deal.next_step:
        out.append(Signal("no_next_step", "risk", "No next step on the calendar", -9, [],
                          "The last call ended without a dated next step."))
    if deal.close_in_days <= 21 and deal.stage in ("Discovery", "Evaluation"):
        out.append(Signal("early_close", "risk", "Close date is ahead of the stage", -8, [],
                          f"Close date is in {deal.close_in_days} days but the deal is still in {deal.stage}."))
    ids = _find(buyer, _BUDGET)
    if ids:
        out.append(Signal("budget", "risk", "Price or budget concern raised", -8, ids[:2],
                          "A buyer raised price or budget in their own words."))
    ids = [s.id for s in buyer if any(c.lower() in s.text.lower() for c in COMPETITORS)]
    if ids:
        out.append(Signal("competitor", "risk", "Competitor in the deal", -6, ids[:1], "A buyer named a competing vendor."))
    ids = _find(buyer, _SECURITY)
    if ids:
        out.append(Signal("security", "risk", "Security review open", -5, ids[:1],
                          "The buyer asked for security documents before the next step."))
    ids = _find(buyer, _POSITIVE)
    if ids:
        out.append(Signal("positive", "good", "Buyer says they are ready or excited", 7, ids[:2], "A buyer said so in their own words."))
    ids = _find(deal.snippets, _PILOT)
    if ids:
        out.append(Signal("pilot", "good", "A pilot is on the table", 3, ids[:1], "A pilot gives a low-risk way to prove value."))
    ids = _find(buyer, _DATED)
    if ids:
        out.append(Signal("dated", "good", "Buyer has a dated reason to act", 4, ids[:1],
                          "A date outside your control gives the deal urgency."))
    if sum(1 for c in deal.contacts if c.engaged) >= 3:
        out.append(Signal("multithreaded", "good", "Three or more people engaged", 5, [], "More than one person can speak for the deal."))
    return out


def score_of(sigs: list[Signal]) -> int:
    return max(5, min(97, BASE + sum(s.points for s in sigs)))


def label_of(score: int) -> str:
    return "Healthy" if score >= 75 else "Watch" if score >= 50 else "At risk"


QUESTION_FOR = {
    "no_economic_buyer": "Who signs the budget for this, and can we get twenty minutes with them before the proposal is reviewed?",
    "champion_quiet": "What would make it easier to bring this to your leadership meeting, and what do you need from us?",
    "no_champion": "Who on your team feels the problem most, and would they join the next call?",
    "no_next_step": "Can we put the next working session on the calendar before we hang up?",
    "early_close": "What has to be true for you to sign by that date, and which of those steps have not started?",
    "budget": "Which line item will you have to defend, and what number would make it an easy yes?",
    "competitor": "What would the other vendor have to show you for it to win, and what would we?",
    "security": "Which documents does your review need from us, and when does the board meet?",
}


def _quote(deal: Deal, cites: list[str]) -> str:
    by = {s.id: s for s in deal.snippets}
    s = by.get(cites[0]) if cites else None
    if not s:
        return ""
    text = s.text if len(s.text) <= 140 else re.split(r"(?<=[.!?]) ", s.text)[0]
    return f" {s.speaker.split()[0]} said: \u201c{text}\u201d"


def brief_lines(deal: Deal, stage: str | None = None, embellish: bool = False) -> list[dict]:
    sigs = signals_for(deal)
    score = score_of(sigs)
    risks = sorted([s for s in sigs if s.tone == "risk"], key=lambda s: s.points)
    goods = [s for s in sigs if s.tone == "good" and s.cites]
    lines: list[dict] = [{
        "kind": "header", "cites": [],
        "text": f"{deal.account} is in {stage or deal.stage} for ${deal.amount_k}k, closing {deal.close_date:%b} {deal.close_date.day}. "
                f"Health is {score} of 100 ({label_of(score).lower()}).",
    }]
    for g in goods:
        lines.append({"kind": "good", "cites": g.cites, "text": f"{g.label}.{_quote(deal, g.cites)}"})
    for r in risks[:4]:
        body = _quote(deal, r.cites) if r.cites else f" {r.detail}"
        lines.append({"kind": "risk", "cites": r.cites, "structural": not r.cites, "text": f"{r.label}.{body}"})
    asked = 0
    for r in risks:
        q = QUESTION_FOR.get(r.kind)
        if q and asked < 3:
            lines.append({"kind": "question", "cites": [], "text": q})
            asked += 1
    if not deal.next_step:
        step = "Book a dated working session with the buyer before anything else is sent."
    else:
        step = f"Confirm the current next step is still on the calendar: {deal.next_step.lower()}."
    lines.append({"kind": "next", "cites": [], "text": step})
    if embellish:
        lines.insert(2, {"kind": "good", "cites": [f"{deal.id}.c9"], "text": "The CFO has already approved a 40 percent discount."})
        lines.insert(3, {"kind": "risk", "cites": [], "text": "Win probability is 91 percent based on similar deals."})
    return lines


def validate_lines(deal: Deal, lines: list[dict]) -> tuple[list[dict], list[dict]]:
    """Code, not the writer, decides what reaches the screen: a claim must cite a real snippet or come from a contact or calendar fact."""
    known = {s.id for s in deal.snippets}
    kept: list[dict] = []
    removed: list[dict] = []
    for ln in lines:
        if ln["kind"] in ("good", "risk"):
            bad = [c for c in ln["cites"] if c not in known]
            if bad:
                removed.append({**ln, "reason": f"cited source {bad[0]} does not exist in this deal"})
                continue
            if not ln["cites"] and not ln.get("structural"):
                removed.append({**ln, "reason": "no source cited and not derived from a contact or calendar fact"})
                continue
        kept.append(ln)
    return kept, removed


def signal_dict(s: Signal) -> dict:
    return {"kind": s.kind, "tone": s.tone, "label": s.label, "points": s.points, "detail": s.detail, "cites": s.cites}
