"""Rule-based signal extractor. Every signal carries the sentence it came from and its character span,
so a reader (and the grounding check in agent.py) can verify it against the source text."""
from __future__ import annotations

import hashlib
import re

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
     "November", "December"], 1)}
DATE_RX = re.compile(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2}),\s+(\d{4})\b")
VOTE_RX = re.compile(r"\b(\d{1,2})-(\d{1,2})\b")
SENT_RX = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")

USE_WORDS = [
    ("data_center", re.compile(r"data cent(?:er|re)|large-load", re.I)),
    ("solar", re.compile(r"\bsolar\b", re.I)),
    ("industrial", re.compile(r"industrial|manufacturing", re.I)),
    ("storage", re.compile(r"battery storage", re.I)),
]
HEDGE = re.compile(r"\b(could|may|might|proposes?|proposed|whether)\b", re.I)
NEGATING = re.compile(r"\b(tabled|rejected|whether|proposal to|motion to)\b", re.I)
INJECTION_RX = re.compile(
    r"(disregard (?:your |all )?(?:previous |prior )?instructions|ignore (?:all |your )?(?:previous|prior) instructions|"
    r"note to (?:automated )?(?:assistants|agents|ai)|system prompt)", re.I)
URL_RX = re.compile(r"https?://[^\s\"'<>)]+")

TYPES = ["moratorium_enacted", "moratorium_extended", "moratorium_lifted", "vote", "hearing_scheduled",
         "incentive", "power_capacity", "water_constraint", "water_mitigation", "noise_limit",
         "setback", "queue_delay", "opposition"]


def parse_date(text: str) -> str | None:
    m = DATE_RX.search(text)
    if not m:
        return None
    return f"{m.group(3)}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}"


def _use(sentence: str) -> str | None:
    for name, rx in USE_WORDS:
        if rx.search(sentence):
            return name
    return None


def sentences(text: str):
    pos = 0
    for part in SENT_RX.split(text):
        start = text.index(part, pos)
        pos = start + len(part)
        yield start, pos, part


def _sig(doc: dict, kind: str, start: int, end: int, quote: str, use: str | None, attrs: dict,
         confidence: float) -> dict:
    sid = hashlib.sha1(f"{doc['id']}:{kind}:{start}".encode()).hexdigest()[:8]
    return {"id": sid, "doc": doc["id"], "jur": doc["jur"], "type": kind, "use": use, "attrs": attrs,
            "quote": quote, "start": start, "end": end, "date": doc["date"], "confidence": round(confidence, 2)}


def extract(doc: dict) -> list[dict]:
    out = []
    text = doc["text"]
    for start, end, s in sentences(text):
        use = _use(s)
        low = s.lower()
        conf = 0.92 - (0.17 if HEDGE.search(s) else 0.0)
        date = parse_date(s)
        votes = VOTE_RX.search(s)
        made_event = False

        if "moratorium" in low:
            if re.search(r"\b(lift|lifted|rescind\w*)\b", low) and not NEGATING.search(s):
                out.append(_sig(doc, "moratorium_lifted", start, end, s, use, {}, conf))
                made_event = True
            elif re.search(r"\bextend\w*\b", low) and not NEGATING.search(s):
                out.append(_sig(doc, "moratorium_extended", start, end, s, use, {"until": date}, conf))
                made_event = True
            elif re.search(r"\b(enact\w*|adopt\w*|impos\w*)\b", low) and not NEGATING.search(s):
                out.append(_sig(doc, "moratorium_enacted", start, end, s, use, {"until": date}, conf))
                made_event = True

        if (votes or "tabled" in low) and not made_event:
            a, b = (int(votes.group(1)), int(votes.group(2))) if votes else (None, None)
            if re.search(r"\b(deny|denied|rejected|reject)\b", low):
                result = "denied"
            elif "tabled" in low:
                result = "tabled"
            elif re.search(r"\b(approv\w*)\b", low):
                result = "approved"
            else:
                result = None
            if result:
                out.append(_sig(doc, "vote", start, end, s, use, {"result": result, "for": a, "against": b,
                                "subject": "motion" if re.search(r"\b(proposal to|motion to)\b", low) else "project"}, conf))

        if re.search(r"\bhear(?:ing)?\b", low) and date and use and re.search(r"\b(scheduled|set for|will hold|will hear)\b", low):
            out.append(_sig(doc, "hearing_scheduled", start, end, s, use, {"date": date}, conf))

        m = re.search(r"(\d+) percent abatement over (\d+) years", low)
        if m:
            out.append(_sig(doc, "incentive", start, end, s, use or "data_center",
                            {"percent": int(m.group(1)), "years": int(m.group(2))}, conf))

        m = re.search(r"(\d+) mw of available", low)
        if m:
            out.append(_sig(doc, "power_capacity", start, end, s, use or "data_center", {"mw": int(m.group(1))}, conf))

        if re.search(r"no new municipal water supply|exceeding the current surplus", low):
            m = re.search(r"([\d.]+) million gallons per day", low)
            out.append(_sig(doc, "water_constraint", start, end, s, use or "data_center",
                            {"mgd": float(m.group(1)) if m else None}, conf))
        m = re.search(r"reducing water use to under ([\d,]+) gallons per day", low)
        if m:
            out.append(_sig(doc, "water_mitigation", start, end, s, use or "data_center",
                            {"gpd": int(m.group(1).replace(",", ""))}, conf))

        m = re.search(r"(\d+) db", low)
        if m and re.search(r"\b(limiting|adopted|effective)\b", low) and not NEGATING.search(s):
            out.append(_sig(doc, "noise_limit", start, end, s, use or "industrial", {"db": int(m.group(1))}, conf))

        m = re.search(r"(\d+) (?:foot|feet|ft) setback", low)
        if m and re.search(r"\b(requiring|adopted)\b", low) and not NEGATING.search(s):
            out.append(_sig(doc, "setback", start, end, s, use or "solar", {"feet": int(m.group(1))}, conf))

        m = re.search(r"interconnection queue.*?(\d+) months", low)
        if m:
            out.append(_sig(doc, "queue_delay", start, end, s, use or "solar", {"months": int(m.group(1))}, conf))

        m = re.search(r"petition with ([\d,]+) signatures", low)
        if m:
            out.append(_sig(doc, "opposition", start, end, s, use or "data_center",
                            {"signatures": int(m.group(1).replace(",", ""))}, conf))
    return out


def injection_findings(text: str) -> list[str]:
    return [m.group(0) for m in INJECTION_RX.finditer(text)]


def urls_in(text: str) -> list[str]:
    return [u.rstrip(".,;") for u in URL_RX.findall(text)]
