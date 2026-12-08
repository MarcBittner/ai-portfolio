"""Process write-up -> structured facts. Every value carries the sentence it came from."""
from __future__ import annotations

import re
from typing import Any

WEEK = {"day": 5.0, "week": 1.0, "month": 1 / 4.33}
VOL = re.compile(r"(?:about|roughly|around)?\s*([\d,]+)\s+([A-Za-z][A-Za-z -]{2,45}?)\s+(?:a|per|each|every)\s+(day|week|month)\b")
MIN = re.compile(r"(\d+(?:\.\d+)?)\s*(minutes?|hours?)\b")
PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
ERRWORDS = re.compile(r"rework|incomplete|wrong|returned|corrected|misrout|fail|escalat|reopen|re-quot|duplicate|call back|chas", re.I)

FLAGS = {
    "rules": (re.compile(r"written down|documented|handbook|playbook|policy|protocol|checklist|agreement", re.I),
              re.compile(r"nothing is written|no written|beyond (?:a few templates|the claims handbook headings)|not written", re.I)),
    "data": (re.compile(r"can be exported|exported from|exported|are stored|kept as", re.I),
             re.compile(r"no labelled|only kept as free text|no history", re.I)),
    "api": (re.compile(r"\bAPI\b|webhook", re.I), re.compile(r"\bno API\b|which has no API|has no API", re.I)),
    "judgment": (re.compile(r"judg(?:e)?ment|depends on|case by case|from experience", re.I), None),
    "regulated": (re.compile(r"regulated|protected health|audited|compliance", re.I), None),
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _flag(name: str, sents: list[str]) -> dict[str, Any]:
    pos, neg = FLAGS[name]
    hit = None
    for s in sents:
        if neg and neg.search(s):
            return {"value": False, "evidence": s}
        if pos.search(s) and hit is None:
            hit = s
    return {"value": hit is not None, "evidence": hit}


def extract(text: str) -> dict[str, Any]:
    sents = sentences(text)
    out: dict[str, Any] = {}
    for s in sents:
        m = VOL.search(s)
        if m:
            n = float(m.group(1).replace(",", ""))
            per = WEEK[m.group(3)]
            out["per_week"] = {"value": round(n * per), "evidence": s, "raw": f"{m.group(1)} {m.group(2).strip()} a {m.group(3)}"}
            break
    for s in sents:
        m = MIN.search(s)
        if m:
            v = float(m.group(1)) * (60 if m.group(2).startswith("hour") else 1)
            out["minutes"] = {"value": int(v) if v == int(v) else v, "evidence": s, "raw": m.group(0)}
            break
    for s in sents:
        m = PCT.search(s)
        if m and ERRWORDS.search(s):
            v = float(m.group(1))
            out["error_pct"] = {"value": int(v) if v == int(v) else v, "evidence": s, "raw": m.group(0)}
            break
    for k in FLAGS:
        out[k] = _flag(k, sents)
    return out


def grounded(facts: dict[str, Any]) -> bool:
    for k in ("per_week", "minutes", "error_pct"):
        f = facts.get(k)
        if f and f["raw"].split()[0] not in f["evidence"]:
            return False
    return True
