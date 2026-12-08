"""Working-backwards document from discovery notes: code extracts and checks, the model may
only word the announcement."""

from __future__ import annotations

import re

from gadesk import llm
from gadesk.data import NOTES

_METRICS = [
    ("Exception emails per month", r"(\d[\d,]*) vendor exception emails a month", "emails", None),
    ("Handling time per exception", r"(\d+) minutes", "minutes", 0.4),
    ("Duplicate payments per quarter", r"(\d+) duplicate payments", "payments", 0.0),
    ("Vendor wait for an answer", r"(\d+) days on average", "days", 0.17),
]
_QUESTIONS = [
    ("Can the agent write to the ERP, or only read?", ("write access",)),
    ("Who owns the approval limit, and what is it?", ("must approve", "controller")),
    ("What does a wrong automatic payment cost, and who bears it?", ("recovered", "cost of")),
    ("What happens when the model is unavailable?", ("unavailable", "fallback", "outage")),
    ("Who is on call for the agent after launch?", ("on-call", "on call", "pager")),
    ("How are bank-detail changes verified?", ("call-back", "callback")),
    ("What do auditors need to see for each payment change?", ("auditors",)),
]


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def extract() -> dict:
    metrics, unmeasurable = [], []
    used = set()
    for name, pat, unit, factor in _METRICS:
        for nid, text in NOTES:
            m = re.search(pat, text)
            if m:
                base = _num(m.group(1))
                target = None if factor is None else round(base * factor, 1)
                metrics.append({"name": name, "baseline": base, "unit": unit, "target": target,
                                "source": nid, "quote": text,
                                "target_basis": "proposed, needs customer sign-off"
                                if target is not None else "not a target: context"})
                used.add(nid)
                break
    for nid, text in NOTES:
        if nid not in used and not re.search(r"\d", text) and re.search(r"\bwants\b", text):
            unmeasurable.append({"source": nid, "quote": text,
                                 "why": "no number and no data source: cannot be a success metric. "
                                        "Ask what 'looked after' would change, e.g. vendor wait."})
    blob = " ".join(t for _, t in NOTES).lower()
    questions = []
    for q, keys in _QUESTIONS:
        hit = next(((nid, t) for nid, t in NOTES if any(k in t.lower() for k in keys)), None)
        questions.append({"question": q, "answered": bool(hit) and any(k in blob for k in keys),
                          "source": hit[0] if hit else None, "quote": hit[1] if hit else None})
    return {"metrics": metrics, "unmeasurable": unmeasurable, "questions": questions}


def announcement_template(metrics: list[dict]) -> str:
    by = {m["name"]: m for m in metrics}
    t, w = by["Handling time per exception"], by["Vendor wait for an answer"]
    return (f"Vendor exception emails now get an answer in about {w['target']:g} day instead of "
            f"{w['baseline']:g}. Routine cases are closed by the agent in minutes; anything that "
            f"moves money or changes bank details goes to a person. Handling time drops from "
            f"{t['baseline']:g} to about {t['target']:g} minutes per exception.")


def _nums(s: str) -> set[str]:
    return {x.rstrip(".") for x in re.findall(r"\d[\d,]*\.?\d*", s)}


def plan(use_model: bool, visitor: str = "") -> dict:
    out = extract()
    base = announcement_template(out["metrics"])
    out["announcement"] = {"text": base, "source": "template"}
    if use_model:
        allowed = _nums(base)
        try:
            r = llm.chat("Write a three-sentence internal launch announcement. Use only the "
                         "numbers given, exactly. No other figures.", base, visitor,
                         max_tokens=120, timeout=75)
            tag = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
            if _nums(r["text"]) <= allowed:
                out["announcement"] = {"text": r["text"].strip(), "source": f"worded by {tag}"}
            else:
                out["announcement"]["source"] = (f"template (a draft from {tag} was rejected: it "
                                                 "contained a figure not in the notes)")
        except llm.GatewayUnavailable as exc:
            out["announcement"]["source"] = f"template (model unavailable: {exc})"
    return out
