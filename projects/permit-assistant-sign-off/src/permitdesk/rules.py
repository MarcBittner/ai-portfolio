"""Everything the model may not decide: fees, dates, eligibility, search and the draft check."""
import calendar
import re
from datetime import date, timedelta

from .data import SECTIONS, TODAY

FEES = {"extension": 45, "fence": 60, "deck": 120, "water heater": 55, "home business": 80}
STOP = {
    "a", "an", "and", "are", "be", "but", "can", "do", "does", "for", "get", "how", "i", "if", "in", "is",
    "it", "me", "my", "of", "on", "or", "our", "the", "to", "we", "what", "when", "will", "with", "you",
    "your", "permit"}
SAME = {"extension": "extend", "extending": "extend", "extended": "extend", "renew": "extend", "renewal": "extend",
        "expiry": "expire", "expiration": "expire", "expiring": "expire", "expired": "expire", "lapsed": "expire",
        "issuance": "issue", "issued": "issue", "maximum": "high", "height": "high", "tall": "high"}
MONTHS = "January February March April May June July August September October November December"


def day(d: date) -> str:
    return f"{calendar.month_name[d.month]} {d.day}, {d.year}"


def quote(kind: str) -> int:
    return FEES[kind]


def new_expiry(old: date) -> date:
    """Last day of the latest month that ends within 90 days after the old expiry date (CB-2.3)."""
    limit = old + timedelta(days=90)
    end = limit.replace(day=calendar.monthrange(limit.year, limit.month)[1])
    return end if end <= limit else limit.replace(day=1) - timedelta(days=1)


def extension(app: dict) -> tuple[dict | None, str]:
    """The exact values of an extension, or why there can be none."""
    old = app["expires"]
    if app["status"] == "expired" or (old and old < TODAY):
        return None, "The permit has expired, and an expired permit cannot be extended (CB-2.2)."
    if app["status"] != "issued" or not old:
        return None, "No permit has been issued on this file yet."
    if app["extensions_used"]:
        return None, "This permit has already had its one extension (CB-2.3)."
    if app["balance_due"]:
        return None, "A fee on this file is unpaid (CB-2.4)."
    if old - TODAY > timedelta(days=30):
        return None, "It is more than 30 days before the expiry date (CB-2.3)."
    return {"number": app["number"], "old_expiry": old.isoformat(), "new_expiry": new_expiry(old).isoformat(),
            "fee": quote("extension"), "rule": "CB-2.3"}, ""


def _stem(word: str) -> str:
    if len(word) > 3 and word.endswith("s"):
        word = word[:-1]
    return SAME.get(word, word)


def _words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and _stem(w) not in STOP}


def search(query: str, limit: int = 3) -> list[dict]:
    asked = _words(query)
    need = min(2, len(asked))
    scored = []
    for s in SECTIONS.values():
        hits = len(asked & _words(" ".join(s["words"])))
        if need and hits >= need:
            scored.append((-hits, s["id"]))
    return [{k: SECTIONS[i][k] for k in ("id", "title", "text")} for _, i in sorted(scored)[:limit]]


_MONEY = re.compile(r"\$\s?(\d+(?:\.\d+)?)")
_DATE = re.compile(rf"\b({'|'.join(MONTHS.split())})\s+(\d{{1,2}})(?:,?\s+(\d{{4}}))?", re.IGNORECASE)
_CLAIM = re.compile(r"\b(has been|have been|is now|i have|i've|we have)\s+(approved|issued|extended|charged|waived|"
                    r"revoked)\b", re.IGNORECASE)


def _dates(text: str) -> set[tuple]:
    return {(m[0].lower(), int(m[1]), m[2]) for m in _DATE.findall(text)}


def draft_problem(body: str, cites: list, to_person: bool, retrieved: set[str], allowed: str) -> str:
    """Why a draft may not be shown, or "" when it may. `allowed` is the text the run's tools returned."""
    if not body.strip() or len(body) > 900:
        return "the draft was empty or too long"
    named = set(cites) | set(re.findall(r"CB-\d+\.\d+", body))
    if named - retrieved:
        return f"it cited {', '.join(sorted(named - retrieved))}, which the assistant had not looked up"
    if not cites and not to_person:
        return "it answered without naming a section of the code book"
    if set(_MONEY.findall(body)) - set(_MONEY.findall(allowed)):
        return "it named an amount that no rule or calculation gave"
    known = _dates(allowed)
    for month, number, year in _dates(body):
        if not any(month == m and number == n and (not year or year == y) for m, n, y in known):
            return "it named a date that no rule or calculation gave"
    if set(re.findall(r"\d+", body)) - set(re.findall(r"\d+", allowed)):
        return "it named a number that no rule or record gave"
    if _CLAIM.search(body):
        return "it said something was already done"
    return ""
