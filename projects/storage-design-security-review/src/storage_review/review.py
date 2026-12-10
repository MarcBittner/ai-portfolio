from __future__ import annotations

import re
from typing import Any

from .rules import ACTORS, BY_ID, RULES, WEIGHT, Rule

NEGATION = r"\b(no|not|never|without|skips?|skipped|does ?n[o']t|do ?n[o']t|will not|won't)\b"
DEFERRED = r"\b(later|planned|future|todo|v2|phase two|next quarter|follow[- ]up)\b"
ORDER = {"critical": 0, "high": 1, "medium": 2}
MAX_CHARS = 8000


def sentences(doc: str) -> list[dict[str, Any]]:
    parts = [p.strip(" -*\t") for p in re.split(r"\n+|(?<=[.!?])\s+", doc[:MAX_CHARS])]
    return [{"n": i, "text": t} for i, t in enumerate((p for p in parts if p), 1)]


def _closes(rule: Rule, text: str) -> bool | None:
    """True: the sentence states the control. False: it names the control to negate or defer it."""
    m = re.search(rule.control, text, re.I)
    if not m:
        return None
    clause = re.split(r"[,;:]", text[: m.start()])[-1]
    return not (re.search(NEGATION, clause, re.I) or re.search(DEFERRED, text, re.I))


def assess(rule: Rule, sents: list[dict[str, Any]]) -> dict[str, Any]:
    surface = [s for s in sents if re.search(rule.surface, s["text"], re.I)]
    if not surface:
        return {"status": "not in scope", "cite": []}
    weak = [s for s in sents if re.search(rule.weak, s["text"], re.I)]
    closing = [s for s in sents if _closes(rule, s["text"]) is True]
    refused = [s for s in sents if _closes(rule, s["text"]) is False]
    if weak or (refused and not closing):
        return {"status": "stated open", "cite": (weak or refused)[:2]}
    if closing:
        return {"status": "covered", "cite": closing[:1]}
    return {"status": "design is silent", "cite": surface[:1]}


def boundaries(sents: list[dict[str, Any]], findings: list[dict[str, Any]]) -> dict[str, Any]:
    actors = [name for name, pat in ACTORS if any(re.search(pat, s["text"], re.I) for s in sents)]
    crossed: dict[str, list[str]] = {}
    for f in findings:
        crossed.setdefault(f["boundary"], []).append(f["id"])
    return {"actors": actors, "crossings": [{"boundary": k, "flaws": v} for k, v in crossed.items()]}


def review(doc: str) -> dict[str, Any]:
    sents = sentences(doc)
    findings, covered, skipped = [], [], []
    for rule in RULES:
        a = assess(rule, sents)
        if a["status"] == "covered":
            covered.append({"id": rule.id, "boundary": rule.boundary, "cite": a["cite"]})
        elif a["status"] == "not in scope":
            skipped.append(rule.id)
        else:
            findings.append({"id": rule.id, "title": rule.title, "severity": rule.severity,
                             "boundary": rule.boundary, "status": a["status"], "cite": a["cite"],
                             "fix": rule.fix, "question": rule.question})
    findings.sort(key=lambda f: (ORDER[f["severity"]], f["status"] != "stated open"))
    sev = [f["severity"] for f in findings]
    if not findings and not covered:
        verdict = "NOT ENOUGH TO REVIEW"
    elif "critical" in sev or sev.count("high") >= 3:
        verdict = "REDESIGN BEFORE CODING"
    elif findings:
        verdict = "BUILD WITH CONDITIONS"
    else:
        verdict = "NO FINDINGS"
    return {
        "verdict": verdict, "risk": sum(WEIGHT[f["severity"]] for f in findings),
        "findings": findings, "covered": covered, "not_in_scope": skipped,
        "boundaries": boundaries(sents, findings), "sentences": sents,
        "flaws": [f["id"] for f in findings],
    }


def summary_text(r: dict[str, Any]) -> str:
    if not r["findings"]:
        return f"{r['verdict']}. {len(r['covered'])} controls found in the text."
    top = r["findings"][0]
    return (f"{r['verdict']}. {len(r['findings'])} findings. Fix first: "
            f"{BY_ID[top['id']].title.lower()}.")
