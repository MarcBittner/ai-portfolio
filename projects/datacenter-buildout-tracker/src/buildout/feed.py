"""Status feed: code parses PO ids, dates and day counts; a model (or keyword rules) only labels."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from buildout import llm
from buildout.data import PO

CLASSES = ("delay", "damage", "ok", "info")


@dataclass
class Message:
    id: int
    text: str
    key: str


FEED = [
    Message(1, "PO-2203 optics (fra1): vendor re-dated the shipment to 2026-04-14, "
               "customs hold at origin.", "delay"),
    Message(2, "PO-2201 servers (fra1): delivered to the dock, 24 of 24 units, serials "
               "scanned.", "ok"),
    Message(3, "PO-2207 PDUs (sin1): two of 40 PDUs failed inspection, replacements ship "
               "within 5 days.", "damage"),
    Message(4, "PO-2210 switches (iad2): delivered 2026-02-24 on schedule, no delay.", "ok"),
    Message(5, "Remote hands (iad2): rack iad2-r03 cabled, link lights green on every "
               "uplink.", "info"),
    Message(6, "Remote hands (iad2): 3 hosts in iad2-r04 fail the memory test in burn-in, "
              "vendor RMA requested.", "damage"),
    Message(7, "PO-2205 cables (sin1): no delay expected, arriving 2026-02-17 as planned.",
            "ok"),
    Message(8, "Colo notice (sin1): a second carrier cross-connect takes 30 days from "
               "order.", "info"),
    Message(9, "PO-2205 cables (sin1): the crates reached the dock two weeks later than "
               "quoted.", "delay"),
]

_PO = re.compile(r"PO-\d{4}")
_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DAYS = re.compile(r"within (\d+) days")
_OK = re.compile(r"no delay|no change|on schedule|as planned|delivered")
_DELAY = re.compile(r"re-dated|delay|slip|pushed|customs hold|backorder")
_DAMAGE = re.compile(r"failed|fail |damaged|crushed|rma|defect")


def classify_rules(text: str) -> str:
    t = text.lower()
    if re.search(r"no delay|no change|on schedule|as planned", t):
        return "ok"
    if _DELAY.search(t):
        return "delay"
    if _DAMAGE.search(t):
        return "damage"
    if _OK.search(t):
        return "ok"
    return "info"


def parse(text: str) -> dict:
    """Quantity facts in a message; `slip` is an absolute date or a day count, never both."""
    po = _PO.search(text)
    d = _DATE.search(text)
    days = _DAYS.search(text)
    return {"po": po.group(0) if po else None,
            "date": date(*map(int, d.groups())) if d else None,
            "days": int(days.group(1)) if days else None}


def slip_for(label: str, facts: dict, po: PO) -> int | None:
    """Days to add to the PO's arrival, or None when the message gives nothing to apply."""
    base = po.order + timedelta(days=po.lead_days)
    if label == "delay" and facts["date"]:
        return max((facts["date"] - base).days, 0)
    if label == "damage" and facts["days"]:
        return facts["days"]
    return None


def apply_feed(pos: list[PO]) -> list[dict]:
    """Seed-time application with the rules classifier; returns the events applied."""
    by = {p.id: p for p in pos}
    events = []
    for m in FEED:
        f = parse(m.text)
        if f["po"] not in by:
            continue
        n = slip_for(classify_rules(m.text), f, by[f["po"]])
        if n:
            by[f["po"]].slip_days += n
            events.append({"message": m.id, "po": f["po"], "slip_days": n})
    return events


LIMIT_LABEL = "free model quota reached for this visitor (gateway cap): keyword rules shown"
SYSTEM = ("You label data-centre status messages. Answer one line per message, exactly "
          "'<number>: <label>' with label one of delay, damage, ok, info. No other text.")


def prompt() -> str:
    return "\n".join(f"{m.id}. {m.text}" for m in FEED)


def parse_labels(text: str) -> dict[int, str] | None:
    got = {int(n): w.lower() for n, w in re.findall(r"(?m)^\s*(\d+)\s*[:.)-]\s*(\w+)", text)}
    if set(got) != {m.id for m in FEED} or any(w not in CLASSES for w in got.values()):
        return None
    return got


def read(pos: list[PO], visitor: str = "") -> dict:
    by = {p.id: p for p in pos}
    rules = {m.id: classify_rules(m.text) for m in FEED}
    labels, source = dict(rules), {
        "kind": "rules", "tier": "offline", "model": "",
        "label": "keyword rules: no model answered" if not llm.configured()
        else "keyword rules: gateway offline tier, unreachable or unusable answer"}
    got = llm.complete(SYSTEM, prompt(), visitor, max_tokens=60)
    if got and got.tier == "limit":
        source = {**source, "tier": "limit", "label": LIMIT_LABEL}
    elif got:
        parsed = parse_labels(got.text)
        if parsed:
            labels = parsed
            source = {"kind": "llm", "tier": got.tier, "model": got.model,
                      "label": got.label or "free hosted model"}
        else:
            source = {**source, "tier": got.tier, "model": got.model,
                      "label": "model answer was not one valid label per message; "
                               "keyword rules shown"}
    rows = []
    for m in FEED:
        f = parse(m.text)
        po = by.get(f["po"])
        n = slip_for(labels[m.id], f, po) if po else None
        note = ""
        if labels[m.id] in ("delay", "damage") and n is None:
            note = "labelled a problem but gives no date or day count: needs a person"
        rows.append({"id": m.id, "text": m.text, "label": labels[m.id], "rules": rules[m.id],
                     "po": f["po"], "slip_days": n, "note": note})
    return {"messages": rows, "source": source}
