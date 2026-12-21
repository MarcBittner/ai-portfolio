import json
import re
from collections import OrderedDict

from socapi import gateway
from socapi.data import BRIEFS, KEYWORDS, NOTES, SEVERITY_WEIGHT, THEMES


def keyword_label(text: str) -> str:
    low = text.lower()
    for theme, words in KEYWORDS.items():
        if any(w in low for w in words):
            return theme
    return "other"


def model_labels(visitor: str) -> tuple[dict[str, str], dict]:
    """Ask the model for a theme per note; anything outside the fixed theme list is dropped."""
    listing = "\n".join(f"{i}: {t}" for i, _, t in NOTES)
    system = "Label each customer note with exactly one theme from: " + ", ".join(THEMES) + '. Reply with JSON only, like {"N1":"theme"}.'
    r = gateway.chat(system, listing, 220, visitor)
    if not r or "text" not in r:
        return {}, r or {"tier": "none"}
    m = re.search(r"\{.*\}", r["text"], re.S)
    try:
        raw = json.loads(m.group(0)) if m else {}
    except ValueError:
        raw = {}
    ids = {i for i, _, _ in NOTES}
    return {k: v for k, v in raw.items() if k in ids and v in THEMES}, r


_LAST: OrderedDict[str, list[dict]] = OrderedDict()


def last_rows(visitor: str) -> list[dict]:
    return _LAST.get(visitor) or read_notes(visitor)["rows"]


def read_notes(visitor: str = "") -> dict:
    model, meta = model_labels(visitor)
    rows = []
    for nid, customer, text in NOTES:
        kw = keyword_label(text)
        used = model.get(nid)
        rows.append({"id": nid, "customer": customer, "text": text, "keyword": kw, "model": used, "label": used or kw,
                     "disagree": bool(used and used != kw)})
    _LAST[visitor] = rows
    while len(_LAST) > 200:
        _LAST.popitem(last=False)
    return {"rows": rows, "tier": meta.get("tier", "none"), "model_name": meta.get("model", ""), "ranking": rank(rows)}


def rank(rows: list[dict]) -> list[dict]:
    """Customers affected times a fixed weight. Computed by code, never by the model."""
    out = []
    for theme in THEMES:
        if theme == "other":
            continue
        mine = [r for r in rows if r["label"] == theme]
        customers = sorted({r["customer"] for r in mine})
        out.append({"theme": theme, "title": THEMES[theme], "notes": [r["id"] for r in mine], "customers": customers,
                    "score": len(customers) * SEVERITY_WEIGHT[theme]})
    return sorted(out, key=lambda x: (-x["score"], x["theme"]))


def brief(theme: str, rows: list[dict], visitor: str = "") -> dict:
    spec = BRIEFS[theme]
    mine = [r for r in rows if r["label"] == theme]
    facts = {"theme": THEMES[theme], "customers": sorted({r["customer"] for r in mine}), "notes": [r["id"] for r in mine], **spec}
    why, by = f"{len(mine)} notes from {len(facts['customers'])} customers ask for this.", "code"
    r = gateway.chat("In one sentence of at most 25 words, say why a security analyst would want this feature. No numbers.",
                     THEMES[theme] + ": " + " / ".join(x["text"] for x in mine), 70, visitor)
    if r and "text" in r and not re.search(r"\d", r["text"]) and len(r["text"].split()) <= 40:
        why, by = why + " " + r["text"], r.get("model") or r.get("tier", "model")
    return {**facts, "why": why, "why_by": by}
