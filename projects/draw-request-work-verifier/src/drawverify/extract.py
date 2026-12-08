"""Reads the inspector's free-text report into one verified percent per budget line.

Rules read explicit percents, "N of M" and plain "complete". Only wording the rules cannot
number goes to the model, which must answer with one value from a fixed list; anything
else is discarded and the line stays unresolved.
"""

import re

from . import llm
from .data import BUCKETS

DATE_RE = re.compile(r"inspection date:\s*(\d{4}-\d{2}-\d{2})", re.I)
PCT_RE = re.compile(r"(\d{1,3})\s*%")
FRACTION_RE = re.compile(r"\b(\d+)\s+of\s+(\d+)\b")
NOT_STARTED_RE = re.compile(r"\b(not (yet )?(started|begun)|no work)\b", re.I)
DONE_RE = re.compile(r"\b(complete|completed|finished|done)\b", re.I)
QUALIFIER_RE = re.compile(r"\b(about|half|mostly|partial|partly|remaining|still|nearly|almost|just|some|part|side|bare|but|except)\b", re.I)

SYSTEM = (
    "You read one sentence from a construction inspection report and say how much of the named work is "
    "finished. Answer with exactly one number from this list and nothing else: "
    + ", ".join(str(b) for b in BUCKETS)
    + ". Examples: 'just started' = 10, 'about half done' = 50, 'mostly done' = 90, 'nearly complete' = 90, "
    "'framing is a quarter done' = 25."
)


def inspection_date(report: str) -> str | None:
    m = DATE_RE.search(report)
    return m.group(1) if m else None


def sentences(report: str) -> list[str]:
    out = []
    for raw in report.splitlines():
        if DATE_RE.search(raw) or not raw.strip():
            continue
        out.extend(s.strip() for s in re.split(r"(?<=[.;])\s+", raw) if s.strip())
    return out


def mentions(sentence: str, line: dict) -> bool:
    low = sentence.lower()
    return any(k in low for k in line["keywords"])


def rule_percent(sentence: str) -> tuple[int, str] | None:
    m = PCT_RE.search(sentence)
    if m:
        return min(100, int(m.group(1))), "percent stated"
    m = FRACTION_RE.search(sentence)
    if m and int(m.group(2)) > 0:
        return min(100, 100 * int(m.group(1)) // int(m.group(2))), "fraction stated"
    if NOT_STARTED_RE.search(sentence):
        return 0, "not started"
    if DONE_RE.search(sentence) and not QUALIFIER_RE.search(sentence):
        return 100, "complete"
    return None


def model_bucket(sentence: str, line: dict, visitor: str) -> tuple[int | None, str]:
    try:
        reply = llm.chat(SYSTEM, f"Work: {line['name']}\nSentence: {sentence}\nNumber:", max_tokens=6, visitor=visitor)
    except llm.Unavailable as e:
        return None, f"model unavailable ({e})"
    m = re.search(r"\d+", reply.text)
    if not m or int(m.group()) not in BUCKETS:
        return None, f"model answer {reply.text.strip()[:20]!r} not in the list"
    return int(m.group()), f"model {reply.tier}: {reply.model}"


def extract(report: str, lines: list[dict], use_model: bool = True, visitor: str = "") -> dict[str, dict]:
    sents = sentences(report)
    result = {}
    for line in lines:
        evidence = []
        for s in sents:
            if not mentions(s, line):
                continue
            hit = rule_percent(s)
            if hit:
                evidence.append({"sentence": s, "pct": hit[0], "by": "rules", "how": hit[1]})
            elif use_model:
                pct, how = model_bucket(s, line, visitor)
                evidence.append({"sentence": s, "pct": pct, "by": "model" if pct is not None else "unresolved", "how": how})
            else:
                evidence.append({"sentence": s, "pct": None, "by": "unresolved", "how": "model switched off"})
        resolved = [e["pct"] for e in evidence if e["pct"] is not None]
        unresolved = any(e["pct"] is None for e in evidence)
        result[line["id"]] = {
            "evidence": evidence,
            "verified": None if unresolved or not resolved else min(resolved),
        }
    return result
