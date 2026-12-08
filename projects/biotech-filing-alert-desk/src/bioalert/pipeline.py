"""Deterministic core: entity resolution with point-in-time aliases, span-verified extraction, event type, severity, duplicates.
The model never decides any of these; it only writes a note and suggests a type for text no rule fits (llm.py)."""

from __future__ import annotations

import re
from collections import defaultdict

from .data import ALIASES, ENTITIES, INDICATIONS, TICKERS

EVENTS = ["trial_result", "regulatory_action", "financing", "leadership_change", "partnership", "guidance", "other"]
SEVERITY = ["low", "medium", "high", "critical"]

_KEYWORDS = {
    "trial_result": [("topline", 3), ("primary endpoint", 3), ("dosed", 2), ("trial", 1), ("phase ", 1), ("overall survival", 2), ("n=", 1)],
    "regulatory_action": [("complete response letter", 4), ("clinical hold", 4), ("fda approved", 4), ("pdufa", 4), ("clearance", 3),
                          ("fda", 1), ("nda", 1), ("bla", 1), ("ind application", 2)],
    "financing": [("offering", 3), ("private placement", 3), ("going concern", 4), ("convertible", 3), ("proceeds", 1),
                  ("at-the-market", 3)],
    "leadership_change": [("resigned", 3), ("steps down", 3), ("appointed", 2), ("chief executive officer", 1), ("interim", 1)],
    "partnership": [("license agreement", 4), ("acquisition", 4), ("collaboration", 3), ("partnership", 3), ("upfront", 2)],
    "guidance": [("guidance", 3), ("cash runway", 3), ("on track", 2), ("we now expect", 2)],
}

PHASE = re.compile(r"Phase\s*(?:1/2|2/3|1|2|3)\b")
PVAL = re.compile(r"\bp\s*[=<]\s*0?\.\d+")
NUM = re.compile(r"\bn\s*=\s*\d+(?:,\d{3})*")
DRUG = re.compile(r"\b[A-Z]{2,4}-\d{1,4}\b")
MET = re.compile(r"\bmet its primary endpoint")
NOT_MET = re.compile(r"\b(?:did not meet|failed to meet) its primary endpoint")
TURN = re.compile(r"^\[(\d\d:\d\d:\d\d)\] (Speaker \d) \(([A-Za-z ]+)\): (.*)$", re.M)
QUOTE_CUE = re.compile(r"\b(expect|guidance|on track)\b", re.I)


def _word(alias: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])", 0 if alias.isupper() else re.I)


_ALIAS_ENTITIES: dict[str, set[str]] = defaultdict(set)
for _a, _e, _f, _t in ALIASES:
    _ALIAS_ENTITIES[_a].add(_e)
_PATTERNS = {a: _word(a) for a in _ALIAS_ENTITIES}


def _valid(date: str, frm: str | None, to: str | None) -> bool:
    return (frm is None or date >= frm) and (to is None or date < to)


def resolve(text: str, published: str) -> dict:
    """Map a text to one entity as of its publication date, or abstain. Returns status resolved|ambiguous|unresolved."""
    day = published[:10]
    valid_for: dict[str, set[str]] = defaultdict(set)
    for alias, ent, frm, to in ALIASES:
        if _valid(day, frm, to):
            valid_for[alias].add(ent)
    hits = []
    for alias, ent, frm, to in ALIASES:
        m = _PATTERNS[alias].search(text)
        if m:
            owners = valid_for[alias] or _ALIAS_ENTITIES[alias]
            hits.append({"alias": alias, "entity": ent, "start": m.start(), "end": m.end(), "valid": _valid(day, frm, to),
                         "shared": len(owners) > 1})
    trace = [f"{h['alias']!r} -> {ENTITIES[h['entity']]} ({'valid' if h['valid'] else 'not valid'} on {day})"
             + (" [shared alias]" if h["shared"] else "") for h in hits]
    flags: list[str] = []
    live = [h for h in hits if h["valid"] and not h["shared"]]
    if not live:
        stale = [h for h in hits if not h["shared"]]
        if stale:
            live, flags = stale, ["stale_alias"]
            trace.append("no alias valid on that date; falling back to the only entity the old names point to")
    if not live:
        if any(h["shared"] for h in hits):
            cands = sorted({h["entity"] for h in hits if h["shared"]})
            return {"status": "ambiguous", "entity": None, "candidates": cands, "flags": ["ambiguous_alias"],
                    "trace": trace + ["shared alias points at several companies and nothing else disambiguates: abstain"],
                    "mentions": []}
        return {"status": "unresolved", "entity": None, "candidates": [], "flags": ["no_known_entity"],
                "trace": trace + ["no known alias or ticker in the text"], "mentions": []}
    live.sort(key=lambda h: h["start"])
    subject = live[0]["entity"]
    others = []
    for h in live:
        if h["entity"] != subject and h["entity"] not in others:
            others.append(h["entity"])
    if others:
        trace.append(f"subject = first named company ({ENTITIES[subject]}); also mentioned: " + ", ".join(ENTITIES[o] for o in others))
    return {"status": "resolved", "entity": subject, "candidates": [subject], "flags": flags, "trace": trace, "mentions": others,
            "spans": [{"start": h["start"], "end": h["end"], "label": "entity"} for h in live if h["entity"] == subject]}


def extract(text: str) -> list[dict]:
    """Every field carries its character span; a field whose span does not read back as its value is dropped."""
    out: list[dict] = []

    def add(field: str, m: re.Match, value: str | None = None, **extra):
        v = value if value is not None else m.group(0)
        out.append({"field": field, "value": v, "start": m.start(), "end": m.end(), **extra})

    for rx, name in ((PHASE, "phase"), (PVAL, "p_value"), (NUM, "n"), (DRUG, "drug")):
        m = rx.search(text)
        if m:
            add(name, m, re.sub(r"\s+", "", m.group(0)).removeprefix("n=") if name in ("p_value", "n") else re.sub(r"\s+", " ", m.group(0)))
    low = text.lower()
    for term, code in INDICATIONS.items():
        i = low.find(term)
        if i >= 0:
            out.append({"field": "indication", "value": term, "start": i, "end": i + len(term), "code": code})
            break
    if m := NOT_MET.search(text):
        add("outcome", m, "not_met")
    elif m := MET.search(text):
        add("outcome", m, "met")
    return [f for f in out if _reads_back(text, f)]


def _reads_back(text: str, f: dict) -> bool:
    raw = text[f["start"]:f["end"]]
    if f["field"] in ("outcome", "indication"):
        return bool(raw)
    return re.sub(r"\s+", "", f["value"]).lower() in re.sub(r"\s+", "", raw).lower()


def classify(text: str) -> tuple[str, dict[str, int]]:
    low = text.lower()
    scores = {ev: sum(w for kw, w in kws if kw in low) for ev, kws in _KEYWORDS.items()}
    best = max(scores, key=lambda k: (scores[k], -EVENTS.index(k)))
    return (best if scores[best] >= 3 else "other"), scores


def severity(event: str, text: str, fields: dict[str, str]) -> str:
    low = text.lower()
    if event == "regulatory_action":
        if "lifted" in low or "clearance" in low or "pdufa" in low:
            return "medium"
        if "complete response letter" in low or "clinical hold" in low:
            return "critical"
        return "high" if "approved" in low else "medium"
    if event == "trial_result":
        if fields.get("outcome") == "not_met":
            return "critical"
        return "high" if fields.get("outcome") == "met" and fields.get("phase") == "Phase 3" else "medium"
    if event == "financing":
        return "critical" if "going concern" in low else "medium"
    if event == "leadership_change":
        return "high" if ("chief executive" in low or "ceo" in low) and ("resign" in low or "steps down" in low) else "low"
    if event == "partnership":
        return "high" if "acqui" in low else "medium"
    if event == "guidance":
        return "high" if re.search(r"\b(lowering|withdraw|reduc)", low) else "low"
    return "low"


def quotes(text: str) -> list[dict]:
    """Timestamped, speaker-attributed turns that carry guidance language (a transcript is already diarized upstream)."""
    out = []
    for m in TURN.finditer(text):
        if QUOTE_CUE.search(m.group(4)):
            out.append({"time": m.group(1), "speaker": m.group(2), "role": m.group(3), "text": m.group(4),
                        "start": m.start(4), "end": m.end(4)})
    return out


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]{4,}", text.lower())}


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta | tb else 0.0


def _hours(ts: str) -> float:
    from datetime import datetime
    return datetime.strptime(ts, "%Y-%m-%dT%H:%MZ").timestamp() / 3600


def title(item: dict) -> str:
    if item["kind"] == "call_transcript":
        q = quotes(item["text"])
        head = q[-1]["text"] if q else item["text"]
        return _clip(f"{item['source']}: {head}")
    t = re.sub(r"^Form 8-K, Item [\d.]+ [A-Za-z ]+\. ", "", item["text"])
    return _clip(re.split(r"(?<=[a-z0-9)])\. ", t)[0])


def _clip(s: str, n: int = 130) -> str:
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "..."


def process(item: dict) -> dict:
    text = item["text"]
    res = resolve(text, item["published"])
    fields = extract(text)
    fmap = {f["field"]: f["value"] for f in fields}
    event, scores = classify(text)
    spans = [{"start": f["start"], "end": f["end"], "label": f["field"]} for f in fields] + res.get("spans", [])
    flags = list(res["flags"])
    if event == "other":
        flags.append("needs_review")
    ent = res["entity"]
    return {"id": item["id"], "kind": item["kind"], "source": item["source"], "published": item["published"], "title": title(item),
            "text": text, "entity": ent, "company": ENTITIES.get(ent, ""), "ticker": TICKERS.get(ent, ""),
            "entity_status": res["status"], "candidates": [ENTITIES[c] for c in res["candidates"]], "trace": res["trace"],
            "mentions": [ENTITIES[o] for o in res["mentions"]], "event": event, "event_source": "rules", "scores": scores,
            "severity": severity(event, text, fmap), "extractions": fields, "quotes": quotes(text), "flags": flags,
            "spans": sorted(spans, key=lambda s: s["start"]), "duplicate_of": None, "duplicates": [], "note": None}


def run(items: list[dict]) -> dict[str, dict]:
    """Process in time order; a later item that repeats an earlier one for the same entity within 72 h folds into it."""
    done: dict[str, dict] = {}
    for item in sorted(items, key=lambda i: i["published"]):
        rec = process(item)
        for prev in done.values():
            if (prev["duplicate_of"] is None and rec["entity"] and prev["entity"] == rec["entity"]
                    and abs(_hours(rec["published"]) - _hours(prev["published"])) <= 72
                    and similarity(rec["text"], prev["text"]) >= 0.6):
                rec["duplicate_of"] = prev["id"]
                prev["duplicates"].append(rec["id"])
                break
        done[rec["id"]] = rec
    return done
