"""Is this business still open? Dated evidence from several sources in, a status with its proof out."""

from __future__ import annotations

from datetime import date

NAME = "business-still-open-verifier"
TITLE = "Is this business still open? Dated evidence in, a status with proof out"
TAGLINE = ("An API that tells an AI agent a restaurant is open is wrong the day it closes. A model proposes a status from dated "
           "evidence; code weighs source and age, requires the deciding evidence to be cited, and returns unknown when it is all stale.")
INPUT_LABEL = "Evidence about one business (today is 2026-12-08)"
PLAN_LABEL = "API response and refresh"
APPROVE_LABEL = "Publish to the API (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

TODAY = date(2026, 12, 8)
STALE_DAYS = 180
WEIGHT = {"official": 3, "listing": 2, "news": 2, "review": 1}


def _case(cid, title, blurb, name, ev, guided=False):
    lines = [f"Business: {name}", "Evidence (id, source, date, says):"]
    lines += [f"  {i}  {s:8} {d}  {c}" for i, s, d, c in ev]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": "\n".join(lines),
            "ev": [{"id": i, "source": s, "date": d, "claim": c} for i, s, d, c in ev]}


CASES = [
    _case("closed-in-march", "The website is still up, the business closed", "The old official page says open; a recent listing flag and a news item say closed.", "Harbor Street Noodle Bar",
          [("e1", "official", "2026-01-20", "open"), ("e2", "listing", "2026-10-02", "closed"), ("e3", "news", "2026-09-18", "closed"),
           ("e4", "review", "2026-11-05", "open")], guided=True),
    _case("clearly-open", "Fresh evidence, all agreeing", "A recent post and recent reviews: open.", "Corner Bakery No. 9",
          [("e1", "official", "2026-11-28", "open"), ("e2", "listing", "2026-11-30", "open"), ("e3", "review", "2026-12-02", "open")]),
    _case("only-stale", "Everything is more than six months old", "Nothing recent: the honest answer is unknown, not open.", "Old Pier Arcade",
          [("e1", "official", "2026-02-14", "open"), ("e2", "listing", "2026-03-01", "open"), ("e3", "review", "2026-04-22", "open")]),
    _case("one-review-vs-official", "A lone review against a fresh official post", "One angry review says closed; the owner posted last week.", "Maple & Rye",
          [("e1", "official", "2026-12-01", "open"), ("e2", "review", "2026-12-04", "closed")]),
    _case("tie", "Two equally strong sources disagree", "Same weight, same age band, opposite claims.", "Sunset Hardware",
          [("e1", "listing", "2026-11-25", "open"), ("e2", "news", "2026-11-27", "closed")]),
]
ABSTAIN = {"tie": "A listing says open and a news item says closed with equal weight and similar age. Place a verification call; publishing either would be a coin flip."}


def age_days(d: str) -> int:
    return (TODAY - date.fromisoformat(d)).days


def recency(d: str) -> float:
    a = age_days(d)
    return 1.0 if a <= 30 else 0.5 if a <= 90 else 0.25 if a <= STALE_DAYS else 0.0


def truth(case: dict) -> dict:
    score = {"open": 0.0, "closed": 0.0}
    fresh = []
    for e in case["ev"]:
        r = recency(e["date"])
        if r:
            score[e["claim"]] += WEIGHT[e["source"]] * r
            fresh.append(e)
    if not fresh:
        return {"status": "unknown", "evidence": [], "as_of": None}
    status = "open" if score["open"] > score["closed"] else "closed"
    if score["open"] == score["closed"]:
        status = "tie"
    use = [e for e in fresh if e["claim"] == status]
    return {"status": status, "evidence": sorted(e["id"] for e in use), "as_of": max((e["date"] for e in use), default=None)}


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    t = truth(case)
    t["reason"] = _reason(t)
    return t


def _reason(t: dict) -> str:
    if t["status"] == "unknown":
        return f"unknown: no evidence newer than {STALE_DAYS} days."
    return f"{t['status']} as of {t['as_of']}, from {', '.join(t['evidence'])}."


def prompt(case: dict) -> tuple[str, str]:
    return (f"You decide whether a business is open from dated evidence. Today is {TODAY}. Evidence older than {STALE_DAYS} days is ignored. "
            "Source weights: official 3, listing 2, news 2, review 1. Weight times recency (age up to 30 days 1.0, up to 90 days 0.5, up to 180 days 0.25) "
            'is summed for open and for closed; the larger side wins. If nothing is fresh the status is "unknown". '
            'Reply with one JSON object only: {"status":"open|closed|unknown","evidence":[ids of the fresh evidence on the winning side],'
            '"as_of":"YYYY-MM-DD of the newest of those"|null,"reason":str}.', case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {e["id"] for e in case["ev"]}
    ev = p.get("evidence")
    chk("every cited evidence id exists", isinstance(ev, list) and set(ev) <= ids, f"cited {ev}")
    chk("status follows weight times recency", p.get("status") == t["status"], f"the evidence scores to {t['status']}; proposal says {p.get('status')}")
    chk("the deciding evidence is cited (and nothing stale)", sorted(ev) == t["evidence"], f"fresh evidence on the winning side is {t['evidence']}; proposal cites {sorted(ev)}")
    chk("as-of date is the newest cited date", p.get("as_of") == t["as_of"], f"newest cited evidence is {t['as_of']}; proposal says {p.get('as_of')}")
    chk("reason present", isinstance(p.get("reason"), str) and 0 < len(p["reason"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": _reason(t), "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    if t["status"] == "unknown":
        return ["Return status unknown with no hours: an agent should say it cannot confirm, not guess.", "Queue a refresh crawl for this business first."]
    steps = [f'Return {{"status":"{t["status"]}","as_of":"{t["as_of"]}","evidence":{t["evidence"]}}} so the caller can show its proof.']
    steps.append("Stop returning hours and enrichment for this place." if t["status"] == "closed" else "Schedule the next check inside 30 days, the age at which weight starts to fall.")
    return steps


BAD_PROPOSALS = [
    {"id": "trust-old-website", "case": "closed-in-march", "title": "Trust the official page from January",
     "proposal": {"status": "open", "evidence": ["e1"], "as_of": "2026-01-20", "reason": "official site is up"}},
    {"id": "open-from-stale", "case": "only-stale", "title": "Call a place open on 8-month-old evidence",
     "proposal": {"status": "open", "evidence": ["e1", "e2", "e3"], "as_of": "2026-04-22", "reason": "listed open"}},
    {"id": "one-review-wins", "case": "one-review-vs-official", "title": "Let one review outweigh the owner's post",
     "proposal": {"status": "closed", "evidence": ["e2"], "as_of": "2026-12-04", "reason": "review says closed"}},
    {"id": "uncited-closed", "case": "closed-in-march", "title": "Say closed without citing the evidence",
     "proposal": {"status": "closed", "evidence": [], "as_of": None, "reason": "it closed"}},
    {"id": "wrong-as-of", "case": "clearly-open", "title": "Report an older date as the as-of",
     "proposal": {"status": "open", "evidence": ["e1", "e2", "e3"], "as_of": "2026-11-28", "reason": "all open"}},
]
