"""Documents -> labelled evaluation items, each validated against its source."""
from __future__ import annotations

from typing import Any

from .text import lead, masked, norm, question_kind, sentences, tokens, values

QUESTION = {
    "duration": "What is the time limit in: \"{s}\"?",
    "amount": "What dollar threshold applies in: \"{s}\"?",
    "rate": "What percentage applies in: \"{s}\"?",
    "approver": "Who must approve or review per: \"{s}\"?",
}
CONFLICT_JACCARD = 0.6


def sections_of(docs: list[dict]) -> list[dict]:
    out = []
    for d in docs:
        for s in d["sections"]:
            out.append({**s, "doc": d["id"], "doc_title": d["title"], "revision": d["revision"],
                        "status": d["status"], "effective": d["effective"]})
    return out


def facts(docs: list[dict]) -> list[dict]:
    """One fact per (sentence, value kind) in every section of every document, with its location."""
    out = []
    for s in sections_of(docs):
        for sent in sentences(s["text"]):
            for kind, val in values(sent):
                out.append({"kind": kind, "value": val, "sentence": sent, "lead": lead(sent, kind),
                            "section": s["id"], "doc": s["doc"], "status": s["status"]})
    return out


def _same_rule(a: dict, b: dict) -> bool:
    ta, tb = set(tokens(a["lead"])), set(tokens(b["lead"]))
    return bool(ta | tb) and len(ta & tb) / len(ta | tb) >= CONFLICT_JACCARD


def conflicts(fs: list[dict]) -> list[dict]:
    cur = [f for f in fs if f["status"] == "current"]
    found = []
    for i, a in enumerate(cur):
        for b in cur[i + 1:]:
            if a["kind"] == b["kind"] and a["doc"] != b["doc"] and _same_rule(a, b) and norm(a["value"]) != norm(b["value"]):
                found.append({"kind": a["kind"], "a": a, "b": b})
    return found


def _conflict_keys(cs: list[dict]) -> set[tuple[str, str]]:
    return {(f["section"], f["sentence"]) for c in cs for f in (c["a"], c["b"])}


def validate_item(item: dict, docs: list[dict]) -> list[str]:
    """Reasons the item cannot go into the gating set; empty means it can."""
    secs = {s["id"]: s for s in sections_of(docs)}
    problems = []
    q = item.get("quote", "")
    src = [secs[i] for i in item["sources"] if i in secs]
    if not src:
        return ["cited section does not exist"]
    if not any(q and q in s["text"] for s in src):
        problems.append("quote is not verbatim in the cited section")
    if norm(item["answer"]) not in norm(q):
        problems.append("answer does not appear in the quote")
    if any(s["status"] != "current" for s in src):
        problems.append("cited document revision is superseded")
    return problems


def build(c: dict[str, Any]) -> dict[str, Any]:
    docs = c["docs"]
    fs = facts(docs)
    cs = conflicts(fs)
    bad = _conflict_keys(cs)
    merged: dict[tuple[str, str, str], dict] = {}
    for f in fs:
        if f["status"] != "current":
            continue
        key = (f["kind"], norm(f["value"]), " ".join(sorted(set(tokens(f["lead"])))))
        it = merged.setdefault(key, {
            "origin": "generated", "kind": f["kind"], "answerable": True,
            "question": QUESTION[f["kind"]].format(s=masked(f["sentence"], f["value"])),
            "answer": f["value"], "quote": f["sentence"], "sources": []})
        if f["section"] not in it["sources"]:
            it["sources"].append(f["section"])
        it["_bad"] = it.get("_bad", False) or (f["section"], f["sentence"]) in bad
    items = list(merged.values())
    for sme in c["sme"]:
        sec = next(s for s in sections_of(docs) if s["id"] == sme["source"])
        sent = next((x for x in sentences(sec["text"]) if norm(sme["answer"]) in norm(x)), "")
        items.append({"origin": "sme", "kind": sme["kind"], "answerable": True, "question": sme["q"],
                      "answer": sme["answer"], "quote": sent, "sources": [sme["source"]],
                      "_bad": (sme["source"], sent) in bad})
    for q in c["unanswerable"]:
        items.append({"origin": "sme", "kind": question_kind(q) or "none", "answerable": False, "question": q,
                      "answer": "", "quote": "", "sources": [], "_bad": False})
    for n, it in enumerate(items, 1):
        it["id"] = f"{c['id']}-{n:02d}"
        flagged = it.pop("_bad", False)
        problems = validate_item(it, docs) if it["answerable"] else []
        if flagged:
            problems.append("two current documents state different values for this rule")
        it["problems"] = problems
        it["gating"] = not problems
    covered = {s for it in items for s in it["sources"]}
    fact_sections = {f["section"] for f in fs if f["status"] == "current"}
    quarantined = [it for it in items if not it["gating"]]
    return {
        "customer": c["id"], "items": items, "gating": sum(it["gating"] for it in items),
        "ready": not quarantined and not cs,
        "quarantined": [{"id": it["id"], "question": it["question"], "problems": it["problems"]} for it in quarantined],
        "conflicts": [{"kind": x["kind"], "rule": x["a"]["lead"], "values": [x["a"]["value"], x["b"]["value"]],
                       "sources": [x["a"]["section"], x["b"]["section"]]} for x in cs],
        "coverage": {"sections_with_facts": len(fact_sections), "covered": len(fact_sections & covered),
                     "uncovered": sorted(fact_sections - covered)},
        "superseded_docs": [d["id"] for d in docs if d["status"] != "current"],
    }
