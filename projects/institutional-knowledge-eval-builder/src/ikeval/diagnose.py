"""Why a workflow failed, what to change, and what the customer still has to decide."""
from __future__ import annotations

from collections import Counter
from typing import Any

from .build import sections_of
from .text import tokens

FIX = {
    "stale_revision": "Mark the old revision superseded in the document index (revision and effective date) and re-ingest; retrieval must only see current revisions.",
    "wrong_section": "Retrieval picked another section. Add the customer's wording to the glossary or split the section so the rule has its own heading.",
    "wrong_value": "Right section, wrong figure. Extract the answer from the best-matching sentence, not the first figure in the section.",
    "answered_unanswerable": "The question has no answer in the documents. Add an evidence threshold so weak matches are declined.",
    "declined_answerable": "The answer exists but the question's wording does not match the source. Add the missing terms to the customer glossary.",
}


def _loc(c: dict) -> dict[str, dict]:
    return {s["id"]: s for s in sections_of(c["docs"])}


def diagnose(c: dict, rows: list[dict]) -> dict[str, Any]:
    secs = _loc(c)
    failures = []
    for r in rows:
        if r["pass"]:
            continue
        d: dict[str, Any] = {"id": r["id"], "question": r["question"], "cause": r["cause"], "answer": r["answer"],
                             "gold": r["gold"], "cited": r["section"], "gold_sources": r["gold_sources"],
                             "fix": FIX[r["cause"]]}
        if r["cause"] == "stale_revision" and r["section"] in secs:
            s = secs[r["section"]]
            d["detail"] = f"cites {s['doc_title']} revision {s['revision']} (effective {s['effective']}), superseded"
        elif r["cause"] == "wrong_value":
            d["detail"] = f"cited the right section {r['section']} but answered '{r['answer']}' instead of '{r['gold']}'"
        elif r["cause"] == "declined_answerable" and r["gold_sources"]:
            gold = " ".join(secs[s]["text"] for s in r["gold_sources"] if s in secs)
            missing = sorted(set(tokens(r["question"])) - set(tokens(gold)))
            d["detail"] = "question words not found in the source: " + ", ".join(missing[:6])
        elif r["cause"] == "answered_unanswerable":
            d["detail"] = f"answered '{r['answer']}' from {r['section']}; the documents do not cover this"
        else:
            d["detail"] = f"cited {r['section']}, expected {', '.join(r['gold_sources'])}"
        failures.append(d)
    causes = Counter(f["cause"] for f in failures)
    main = causes.most_common(1)[0][0] if causes else None
    return {"failures": failures, "causes": dict(causes), "main_cause": main, "main_fix": FIX.get(main) if main else None}


def risks(c: dict, built: dict) -> list[dict[str, Any]]:
    out = []
    for d in c["docs"]:
        if d["status"] != "current":
            out.append({"severity": "high", "text": f"Superseded revision {d['revision']} of {d['title']} is still in the index",
                        "why": f"Effective {d['effective']}; any workflow that can see it may cite a rule that no longer applies.",
                        "sources": [d["id"]]})
    for x in built["conflicts"]:
        out.append({"severity": "high", "text": f"Two current documents disagree: {x['rule'].lower()}",
                    "why": f"{x['values'][0]} in {x['sources'][0]} versus {x['values'][1]} in {x['sources'][1]}. A subject-matter expert must decide; items on this rule are excluded from scoring.",
                    "sources": x["sources"]})
    for s in built["coverage"]["uncovered"]:
        out.append({"severity": "medium", "text": f"Section {s} has checkable figures but no eval item", "why": "Untested part of the corpus.", "sources": [s]})
    return out


def platform_feedback(per_customer: dict[str, dict]) -> list[dict[str, Any]]:
    seen: dict[str, list[str]] = {}
    for cid, dx in per_customer.items():
        for cause in dx["causes"]:
            seen.setdefault(cause, []).append(cid)
    out = []
    for cause, who in sorted(seen.items(), key=lambda kv: -len(kv[1])):
        out.append({"cause": cause, "customers": who, "recurring": len(who) >= 2,
                    "ask": FIX[cause] if len(who) >= 2 else "Seen once; watch before building."})
    return out
