"""Checks a recorded model answer against the contract, then does the change-order arithmetic."""
import json
import math
import re
from collections import Counter
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path

from . import contract as c

ANSWERS = json.loads((Path(__file__).with_name("answers.json")).read_text())
MAX_HOURS = 120
VERDICTS = ("in", "out", "partly")


def squash(s: str) -> str:
    return " ".join(s.split())


def contract_text() -> str:
    lines = [c.TITLE, c.PARTIES]
    for page in c.PAGES:
        lines += [f"{n}. {title}. {' '.join(sentences)}" for n, title, sentences in page]
    return "\n".join(lines)


def section_of(quote: str) -> str | None:
    q = squash(quote)
    if len(q) < 25:
        return None
    for page in c.PAGES:
        for n, _, sentences in page:
            if q in squash(" ".join(sentences)):
                return n
    return None


def read_answer(raw: str) -> dict:
    """The model's text as a checked answer; {'ok': False, 'why': ...} when it cannot be used."""
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        a = json.loads(m.group(0)) if m else None
    except ValueError:
        a = None
    if not isinstance(a, dict) or a.get("verdict") not in VERDICTS:
        return {"ok": False, "why": "The answer does not say in, out or partly.", "quote": ""}
    quote = a.get("quote") or ""
    if not quote:
        return {"ok": False, "why": "The answer quotes no sentence.", "quote": ""}
    quotes = [quote] + ([a["quote_included"]] if a["verdict"] == "partly" and a.get("quote_included") else [])
    sections = []
    for q in quotes:
        n = section_of(q)
        if n is None:
            return {"ok": False, "why": "The quoted sentence does not stand word for word in the contract.", "quote": q}
        sections.append({"section": n, "quote": squash(q)})
    short = {k: squash(str(a.get(k) or "")).rstrip(".")[:90] for k in ("asked_included", "asked_outside")}
    if a["verdict"] != "in" and not short["asked_outside"]:
        return {"ok": False, "why": "The answer does not name what is outside the contract.", "quote": quote}
    return {"ok": True, "verdict": a["verdict"], "quotes": sections, **short}


def add_working_days(start: date, days: int) -> date:
    d = start
    while days > 0:
        d += timedelta(days=1)
        days -= d.weekday() < 5
    return d


def long_date(d: date) -> str:
    return f"{d:%A}, {d:%B} {d.day}, {d.year}"


def removable() -> list[dict]:
    return [{"id": n, "name": name, "hours": h} for n, h, r, name in c.DELIVERABLES if r]


def smallest_cover(hours: int) -> list[str]:
    items = removable()
    sets = [s for k in range(1, len(items) + 1) for s in combinations(items, k)]
    fits = [s for s in sets if sum(i["hours"] for i in s) >= hours]
    best = min(fits or [tuple(items)], key=lambda s: (sum(i["hours"] for i in s), len(s)))
    return [i["id"] for i in best]


def pick_answer(mail_id: str) -> tuple[str, str]:
    """The recorded answer most runs agree with, and one line saying how far they agree."""
    runs = [(a["raw"], read_answer(a["raw"])) for a in ANSWERS["answers"] if a["mail"] == mail_id]
    good = [(raw, r) for raw, r in runs if r["ok"]]
    if not good:
        return runs[0][0], ""

    def key(r):
        return r["verdict"], r["quotes"][0]["section"]

    top = Counter(key(r) for _, r in good).most_common(1)[0][0]
    raw, chosen = next((raw, r) for raw, r in good if key(r) == top)
    same = sum(r["verdict"] == chosen["verdict"] for _, r in runs)
    quoted = sum(key(r) == top for _, r in good)
    line = f"Asked {len(runs)} times when this page was built: {same} gave this verdict, {quoted} also this sentence."
    return raw, line


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def check(mail_id: str, hours: int | None = None, take_out: list[str] | None = None, raw: str | None = None) -> dict:
    mail = next((m for m in c.MAILS if m["id"] == mail_id), None)
    if mail is None:
        raise KeyError(mail_id)
    recorded_raw, agreement = pick_answer(mail_id)
    answer = read_answer(recorded_raw if raw is None else raw)
    if not answer["ok"]:
        return {**answer, "refused": True}
    out = {**answer, "refused": False, "agreement": agreement}
    if answer["verdict"] == "in":
        q = answer["quotes"][0]
        out["draft"] = (f"Hi {mail['first']},\n\nYes, that is part of the work we agreed. Section {q['section']} of the "
                        f"statement of work says: \"{q['quote']}\"\n\nThere is no extra cost and the go-live date stays "
                        f"{long_date(c.GO_LIVE)}.")
        return out

    hours = (mail["hours"] or 8) if hours is None else hours
    hours = max(1, min(MAX_HOURS, hours))
    known = {i["id"]: i for i in removable()}
    ids = smallest_cover(hours) if take_out is None else [i for i in known if i in take_out]
    freed = sum(known[i]["hours"] for i in ids)
    days = math.ceil(hours / c.EXTRA_HOURS_PER_DAY)
    price, new_date = hours * c.RATE, add_working_days(c.GO_LIVE, days)
    q = answer["quotes"][0]
    swap_ok = freed >= hours

    lines = [f"Hi {mail['first']},", "", "Thanks for the note."]
    if answer["verdict"] == "partly" and answer["asked_included"]:
        lines += ["", f"Already included, and we will do it: {answer['asked_included']}."]
    lines += ["", f"Not part of what we signed: {answer['asked_outside']}. Section {q['section']} of the statement of work "
                  f"says: \"{q['quote']}\"", "",
              "We can add it in one of two ways:" if swap_ok else "We can add it this way:", "",
              f"{'1. ' if swap_ok else ''}Change order: {hours} more hours, ${price:,}, and go-live moves from "
              f"{long_date(c.GO_LIVE)} to {long_date(new_date)}."]
    if swap_ok:
        names = join([f"section {i} ({known[i]['name']}, {known[i]['hours']} hours)" for i in ids])
        lines.append(f"2. Same budget and date: we take out {names} and put this in instead.")
    lines += ["", "Tell me which you prefer and I will send the paperwork. Until then we keep to the signed scope."]

    out.update(hours=hours, price=price, days=days, new_date=long_date(new_date), take_out=ids, freed=freed,
               swap_ok=swap_ok, draft="\n".join(lines))
    return out


def recorded() -> dict:
    return {"model": ANSWERS["model"], "date": ANSWERS["date"], "total": len(ANSWERS["answers"])}
