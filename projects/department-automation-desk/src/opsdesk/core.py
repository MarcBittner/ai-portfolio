"""Scoring and the four pilot tools. Code decides; a model only reads free text and its answer is checked."""

from __future__ import annotations

import json
import re

from opsdesk import data, llm

DAY_COST = 600
AGREEMENT_NEEDED = 80


def score(r: dict) -> dict:
    hours = r["runs"] * 52 / 12 * r["minutes"] / 60 * r["share"] / 100
    value = hours * data.RATES[r["team"]]
    days = 3 + 2 * r["systems"] + (4 if r["sensitive"] else 0) + (3 if r["free_text"] else 0)
    payback = days * DAY_COST / value if value else 999.0
    if r["decides"]:
        verdict, why = "People decide", "It would decide about a person. A tool may sort or summarise, never reject."
    elif payback <= 3:
        verdict, why = "Build now", "Pays for itself within three months."
    elif payback <= 12:
        verdict, why = "Queue", "Pays back within a year. Build after the faster ones."
    else:
        verdict, why = "Not worth it", "Takes more than a year to pay back. A spreadsheet or a process fix is enough."
    return {"hours_month": round(hours, 1), "value_month": round(value), "build_days": days,
            "payback_months": round(min(payback, 999), 1), "verdict": verdict, "why": why}


def rank(requests: list[dict]) -> list[dict]:
    rows = [{**r, **score(r)} for r in requests]
    order = {"Build now": 0, "Queue": 1, "Not worth it": 2, "People decide": 3}
    return sorted(rows, key=lambda r: (order[r["verdict"]], r["payback_months"]))


def _ask(system: str, prompt: str, visitor: str, max_tokens: int):
    try:
        r = llm.chat(system, prompt, visitor, max_tokens=max_tokens)
        return r["text"].strip(), r["tier"]
    except llm.GatewayUnavailable:
        return None, "rules"


def _json(text: str | None) -> dict:
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def brief(r: dict, visitor: str = "") -> dict:
    fallback = (f"Read each item for {r['team']}, propose the next step, and put it in a review list. A person "
                "approves before anything is changed. Measure how often the proposal is accepted unchanged.")
    text, tier = _ask(
        "You write a short build brief for an internal automation. Three short sentences: what the tool reads, what "
        "it proposes, what a person checks. No lists, no numbers.",
        f"Team: {r['team']}\nRequest: {r['title']}\nPain: {r['pain']}", visitor, 130)
    ok = text and 40 <= len(text) <= 700 and not re.search(r"\d", text)
    return {"text": text if ok else fallback, "source": tier if ok else "template"}


def match_invoice(text: str) -> dict:
    po = re.search(r"PO-\d+", text)
    amounts = re.findall(r"\$([\d,]+\.\d\d)", text)
    amount = float(amounts[-1].replace(",", "")) if amounts else None
    if not po or po.group(0) not in data.POS:
        return {"result": "Hold: no purchase order", "detail": "No known order number on the invoice.", "flag": True}
    vendor, expected = data.POS[po.group(0)]
    if amount is None or vendor.lower() not in text.lower():
        return {"result": "Hold: check by hand", "detail": f"Supplier or amount differs from {po.group(0)}.",
                "flag": True}
    if abs(amount - expected) >= 0.01:
        return {"result": "Hold: amount differs",
                "detail": f"Invoice ${amount:,.2f}, order {po.group(0)} is ${expected:,.2f}.", "flag": True}
    return {"result": f"Ready to pay ${amount:,.2f}", "detail": f"Matches {po.group(0)} for {vendor}.", "flag": False}


def _words(s: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", s.lower()) if len(w) > 3}


def answer_policy(question: str, visitor: str = "") -> dict:
    scored = sorted(((len(_words(question) & _words(f"{k} {v}")), k) for k, v in data.HANDBOOK.items()),
                    reverse=True)
    hits, section = scored[0]
    if hits < 1:
        return {"result": "Send to the People team", "detail": "The handbook does not cover this.", "flag": True,
                "source": "rules"}
    passage = data.HANDBOOK[section]
    text, tier = _ask("Answer the question in one sentence using only the handbook passage.",
                      f"Passage: {passage}\nQuestion: {question}", visitor, 80)
    grounded = text and len(text) < 300 and set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", passage)) \
        and len(_words(text) & _words(passage)) >= 3
    return {"result": text if grounded else passage, "detail": f"Handbook: {section}", "flag": False,
            "source": tier if grounded else "handbook text"}


def route_ticket(text: str, visitor: str = "") -> dict:
    low = text.lower()
    hits = {team: sum(bool(re.search(rf"\b{w}\b", low)) for w in words) for team, words in data.ROUTES.items()}
    team = max(hits, key=hits.get)
    source = "rules"
    if not hits[team]:
        out, tier = _ask(f"Pick the owner of this ticket. Answer JSON {{\"team\": one of {list(data.ROUTES)} or "
                         "\"unsure\"}.", text, visitor, 30)
        team = _json(out).get("team")
        if team not in data.ROUTES:
            return {"result": "Needs a person", "detail": "Not clear enough to route. Ask the sender.", "flag": True,
                    "source": source}
        source = tier
    urgent = any(u in low for u in data.URGENT)
    return {"result": f"{team}, {'urgent' if urgent else 'normal'}",
            "detail": "Forward to that queue.", "flag": False, "source": source}


DAYS = {"monday": "Mon", "tuesday": "Tue", "wednesday": "Wed", "thursday": "Thu", "friday": "Fri"}


def book_interview(text: str, taken: set[str]) -> dict:
    low = text.lower()
    if "following week" in low or "next week" in low:
        return {"result": "Reply by hand", "detail": "Candidate asks for another week.", "flag": True}
    for clause in re.split(r"[.!?]|, or | or ", low):
        day = next((short for long, short in DAYS.items() if long in clause), None)
        if not day or re.search(r"\bis out\b|\bnot\b|can't|cannot", clause):
            continue
        after = re.search(r"after (\d{1,2})", clause)
        at = re.search(r"at (\d{1,2})", clause)
        for slot in data.SLOTS[day]:
            hour = int(slot[:2])
            fits = f"{day} {slot}" not in taken
            fits &= not ("morning" in clause and hour >= 12) and not ("afternoon" in clause and hour < 12)
            if after:
                fits &= hour >= (int(after.group(1)) + 12 if int(after.group(1)) < 8 else int(after.group(1)))
            if at:
                fits &= hour % 12 == int(at.group(1)) % 12
            if fits:
                taken.add(f"{day} {slot}")
                return {"result": f"Offer {day} {slot}", "detail": "Open on the interviewer calendar.", "flag": False}
    return {"result": "Reply by hand", "detail": "No open slot matches what was written.", "flag": True}


def run_tool(key: str, visitor: str = "") -> list[dict]:
    taken: set[str] = set()
    out = []
    for item_id, text in data.INBOX[key]:
        if key == "invoices":
            res = match_invoice(text)
        elif key == "policy":
            res = answer_policy(text, visitor)
        elif key == "tickets":
            res = route_ticket(text, visitor)
        else:
            res = book_interview(text, taken)
        out.append({"id": item_id, "input": text, "source": "rules", **res, "review": None})
    return out


def pilot(items: list[dict]) -> dict:
    done = [i for i in items if i["review"]]
    right = sum(i["review"] == "approve" for i in done)
    agreement = round(100 * right / len(done)) if done else 0
    ready = bool(items) and len(done) == len(items) and agreement >= AGREEMENT_NEEDED
    if not items:
        note = "Run the tool to start a pilot."
    elif len(done) < len(items):
        note = f"Review {len(items) - len(done)} more before rollout."
    elif ready:
        note = "The reviewer agreed often enough. It can be rolled out."
    else:
        note = f"Agreement is under {AGREEMENT_NEEDED}%. Fix the tool and run the pilot again."
    return {"reviewed": len(done), "total": len(items), "agreement": agreement, "ready": ready, "note": note}
