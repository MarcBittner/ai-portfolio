"""The two jobs the model does: read a terminal notice, and word the dispute. Code checks both."""
from __future__ import annotations

import contextlib
import json
import re
from datetime import date

from demurrage_audit import data, llm

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
APPOINTMENT_WORDS = re.compile(r"appointment|empty return|return slot", re.I)


def dates_in(text: str, year: int = 2026) -> list[date]:
    found = []
    pattern = rf"\b({'|'.join(MONTHS)})\s+(\d{{1,2}})(?:\s*(?:and|to|through|-)\s*(\d{{1,2}})\b)?"
    for m in re.finditer(pattern, text, re.I):
        month = MONTHS.index(m.group(1).lower()) + 1
        for g in (m.group(2), m.group(3)):
            if g:
                with contextlib.suppress(ValueError):
                    found.append(date(year, month, int(g)))
    found += [date.fromisoformat(s) for s in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text) if _valid(s)]
    return sorted(set(found))


def _valid(s: str) -> bool:
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def check_proposal(proposal, text: str) -> tuple[bool, str]:
    if not isinstance(proposal, dict) or proposal.get("type") != "no_appointment":
        return False, "not a missed-return-appointment exception"
    try:
        a, b = date.fromisoformat(proposal["from"]), date.fromisoformat(proposal["to"])
    except (KeyError, TypeError, ValueError):
        return False, "dates are missing or not real dates"
    stated = dates_in(text)
    if a not in stated or b not in stated:
        return False, "a proposed date is not written in the notice"
    if not 0 <= (b - a).days <= 14:
        return False, "date range is reversed or longer than 14 days"
    if not APPOINTMENT_WORDS.search(text):
        return False, "the notice does not mention return appointments"
    return True, "dates appear in the notice and the type is allowed"


def rule_read(text: str):
    found = dates_in(text)
    if not found or not APPOINTMENT_WORDS.search(text):
        return None
    return {"type": "no_appointment", "from": found[0].isoformat(), "to": found[-1].isoformat()}


def read_notice(text: str, visitor: str = "") -> dict:
    reply = llm.chat(
        'Extract from a terminal notice. Reply with JSON only: {"type":"no_appointment","from":"YYYY-MM-DD",'
        '"to":"YYYY-MM-DD"} if it says empty return appointments were unavailable on stated dates, '
        'otherwise {"type":"none"}. The year is 2026.',
        text, "", visitor, max_tokens=80)
    rejected = None
    if reply["tier"] != "offline":
        m = re.search(r"\{.*?\}", reply["text"], re.S)
        try:
            proposal = json.loads(m.group(0)) if m else None
        except ValueError:
            proposal = None
        ok, why = check_proposal(proposal, text)
        if ok:
            return {"proposal": proposal, "source": "model", "tier": reply["tier"], "label": reply["label"], "check": why}
        rejected = why
    proposal = rule_read(text)
    note = f"model reply rejected ({rejected})" if rejected else reply["label"]
    if proposal and check_proposal(proposal, text)[0]:
        return {"proposal": proposal, "source": "date rules", "tier": "offline", "label": note,
                "check": "dates appear in the notice and the type is allowed"}
    return {"proposal": None, "source": "date rules", "tier": "offline", "label": note,
            "check": "no dated exception found, so nothing changes"}


def facts_of(result: dict) -> list[str]:
    return [f"{r['line']} container {r['container']} {r['charge']}: billed ${r['billed']:,}, allowed "
            f"${r['allowed']:,}, dispute ${r['overcharge']:,} because " +
            "; ".join(f["text"] for f in r["findings"])
            for r in result["lines"] if r["verdict"] == "dispute"]


def check_letter(text: str, result: dict) -> tuple[bool, str]:
    amounts = {result["totals"]["dispute"], len(result["lines"])}
    for r in result["lines"]:
        amounts |= {r["billed"], r["allowed"], r["overcharge"], r["rate"], *(f["amount"] for f in r["findings"])}
    stated = {int(float(a.replace(",", ""))) for a in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", text)}
    if stated - amounts:
        return False, f"states an amount that was not computed: ${min(stated - amounts):,}"
    known = {r["container"] for r in result["lines"] if r["verdict"] == "dispute"}
    other = set(re.findall(r"\b[A-Z]{4}\d{7}\b", text)) - known
    if other:
        return False, f"names a container that is not in dispute: {sorted(other)[0]}"
    if result["totals"]["dispute"] not in stated:
        return False, "does not state the disputed total"
    return True, "every amount and container matches the audit"


def dispute_letter(result: dict, visitor: str = "") -> dict:
    t, inv = result["totals"], data.INVOICE
    opening = (f"We dispute ${t['dispute']:,} of invoice {inv['number']}. The {t['lines_dispute']} lines below "
               "do not match the terminal and carrier events or the tariff. Please issue a corrected invoice.")
    reply = llm.chat(
        "Write a two sentence opening for a freight invoice dispute. Polite and direct. State the disputed "
        "total exactly as given. No other numbers, no placeholders, no greeting.",
        f"Invoice {inv['number']}. Disputed total ${t['dispute']:,}. {t['lines_dispute']} lines disputed.",
        opening, visitor, max_tokens=110)
    label, tier = reply["label"], reply["tier"]
    if tier != "offline":
        ok, why = check_letter(reply["text"], result)
        if ok:
            opening = reply["text"]
        else:
            tier, label = "offline", f"deterministic template (model text rejected: {why})"
    body = opening + "\n\n" + "\n".join("- " + f for f in facts_of(result))
    ok, why = check_letter(body, result)
    return {"text": body, "tier": tier, "label": label, "checks_passed": ok, "check": why}
