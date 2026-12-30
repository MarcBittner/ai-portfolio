"""Join records to accounts, score them, pick the next play, and check a draft. Code decides; a model only words."""
from __future__ import annotations

import re
from datetime import date

from .data import ACCOUNTS, RECORDS, TODAY

GROUPS = {"seat_limit": "product", "usage_up": "product", "trial_start": "product",
          "pricing_visit": "intent", "hiring": "intent", "meeting": "relationship", "ticket": "none", "opt_out": "none"}
BASE = {"seat_limit": 30, "usage_up": 20, "trial_start": 10, "pricing_visit": 25, "hiring": 15, "meeting": 20}
DEFAULTS = {"product": 1.0, "intent": 1.0, "relationship": 1.0, "half_life": 21}


def _key(name: str) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    return "".join(w for w in words if w not in {"inc", "llc", "ltd", "group", "co"})


def resolve(joined: list[str]) -> tuple[dict[str, list[dict]], list[dict]]:
    """A domain match joins; a name match joins only when the record carries no domain. A name match with another domain waits for a person."""
    by_domain = {a["domain"]: k for k, a in ACCOUNTS.items()}
    by_name = {_key(a["name"]): k for k, a in ACCOUNTS.items()}
    matched: dict[str, list[dict]] = {k: [] for k in ACCOUNTS}
    held = []
    for r in RECORDS:
        k, how = by_domain.get(r["domain"]), "domain"
        if not k and not r["domain"]:
            k, how = by_name.get(_key(r["seen_as"])), "name"
        if not k:
            maybe = by_name.get(_key(r["seen_as"]))
            if maybe and r["id"] in joined:
                k, how = maybe, "a person"
            else:
                held.append({**r, "maybe": maybe})
                continue
        matched[k].append({**r, "joined_by": how})
    return matched, held


def score(signals: list[dict], weights: dict) -> tuple[int, list[dict]]:
    total, parts = 0.0, []
    for s in signals:
        if s["kind"] not in BASE:
            continue
        age = (date.fromisoformat(TODAY) - date.fromisoformat(s["date"])).days
        pts = BASE[s["kind"]] * weights[GROUPS[s["kind"]]] * 0.5 ** (age / weights["half_life"])
        total += pts
        parts.append({"id": s["id"], "points": round(pts, 1), "age_days": age})
    return round(total), parts


def play(account: dict, signals: list[dict], points: int) -> dict:
    kinds = {s["kind"] for s in signals}
    if account["opted_out"] or "opt_out" in kinds:
        return {"play": "Do not contact", "why": "They asked us not to email them. No score changes that.", "send": False}
    if account["open_ticket"] or "ticket" in kinds:
        return {"play": "Fix first", "why": "A support ticket is open. Hand to support before anyone sells more.", "send": False}
    if points < 15:
        return {"play": "Wait", "why": "Too little, or too old, to be worth their attention.", "send": False}
    if account["stage"] == "customer":
        return {"play": "Expand", "why": "A customer running out of room.", "send": True}
    if account["stage"] == "trial":
        return {"play": "Help the trial", "why": "The trial is in use now.", "send": True}
    return {"play": "Book a first call", "why": "A prospect with a reason to talk now.", "send": True}


def rank(joined: list[str], weights: dict) -> tuple[list[dict], list[dict]]:
    matched, held = resolve(joined)
    base = {k: score(v, DEFAULTS)[0] for k, v in matched.items()}
    start = sorted(base, key=lambda k: -base[k])
    rows = []
    for k, sigs in matched.items():
        points, parts = score(sigs, weights)
        rows.append({"key": k, **ACCOUNTS[k], "score": points, "parts": parts, "signals": sigs, **play(ACCOUNTS[k], sigs, points)})
    rows.sort(key=lambda r: -r["score"])
    for i, r in enumerate(rows):
        r["moved"] = start.index(r["key"]) - i
    return rows, held


def template(account: dict, signals: list[dict]) -> str:
    facts = [s for s in signals if s["public"] and s["kind"] in BASE]
    facts.sort(key=lambda s: s["date"], reverse=True)
    lines = [f"Hi {account['name']} team,"]
    lines += [f"{s['text']}. [{s['id']}]" for s in facts[:2]]
    lines.append("Would a short call next week be useful?")
    return "\n".join(lines)


PROMISES = re.compile(r"guarantee|discount|free of charge|\d+\s*%\s*off|we promise|risk[- ]free", re.I)
PRIVATE_HINTS = re.compile(r"pricing page|your visit|you (visited|viewed|read|browsed)|saw you|on our (site|website)", re.I)
# a whole greeting, a question that cites nothing, or a sign-off: nothing else may go without a record
SMALL_TALK = re.compile(r"^((hi|hello|dear)\b[^,.!?]{0,40}|(would|could|can|shall|are you|do you|is this)\b[^,.!]*\?|(best|thanks|regards)\b[^.!?]{0,30})$", re.I)
CITED_AT_END = re.compile(r"\[s\d+\][.!?]?$")


def check(draft: str, signals: list[dict]) -> list[str]:
    """Every problem that stops a send. A sentence that states something must cite a signal we hold, and its numbers must be in it."""
    by_id = {s["id"]: s for s in signals}
    problems = []
    if PROMISES.search(draft):
        problems.append("Makes a promise or a price offer that nobody approved.")
    if PRIVATE_HINTS.search(draft):
        problems.append("Tells them we watched them. Web visits are for ranking, never for the message.")
    for line in re.split(r"\n+|(?<=[.!?])\s+(?!\[)|(?<=\])\s+|(?<=team,)\s+", draft):
        line = line.strip()
        if not line:
            continue
        cites = re.findall(r"\[(s\d+)\]", line)
        words = re.sub(r"\[s\d+\]", "", line).strip(" .,")
        if cites and not CITED_AT_END.search(line):
            problems.append(f"The record must be cited at the end of its sentence: “{words}”.")
        if not words:
            continue
        unknown = [c for c in cites if c not in by_id]
        if unknown:
            problems.append(f"Cites {', '.join(unknown)}, which is not a signal of this account.")
        if any(c in by_id and not by_id[c]["public"] for c in cites):
            problems.append("Cites a signal they never told us about.")
        allowed = {n for c in cites if c in by_id for n in re.findall(r"\d+", by_id[c]["text"])}
        extra = [n for n in re.findall(r"\d+", words) if n not in allowed]
        if extra and (cites or SMALL_TALK.match(words)):
            problems.append(f"Number {', '.join(extra)} is not in any signal it cites: “{words}”.")
        if not cites and not SMALL_TALK.match(words):
            problems.append(f"States something with no signal behind it: “{words}”.")
    return list(dict.fromkeys(problems))
