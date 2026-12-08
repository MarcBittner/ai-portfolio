"""Candidate question-answering workflows, all deterministic. Each returns an answer, the cited section, and a trace."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any

from .build import sections_of
from .text import norm, question_kind, sentences, tokens, values

WORKFLOWS = {
    "v1": "Whole-document keyword match; first matching value in the document; never declines",
    "v2": "Section retrieval (BM25); first matching value in the section; never declines",
    "v3": "Current revisions only, sentence-level retrieval, customer glossary, declines when evidence is thin",
}
DECLINE_BELOW = 3.5


class Index:
    def __init__(self, docs: list[dict], units: list[dict]):
        self.docs, self.units = docs, units
        self.tok = [tokens(u["text"]) for u in units]
        self.df = Counter(t for ts in self.tok for t in set(ts))
        self.avg = sum(len(t) for t in self.tok) / max(len(self.tok), 1)

    def score(self, q: list[str], i: int) -> float:
        tf, n, total = Counter(self.tok[i]), len(self.tok[i]), len(self.units)
        s = 0.0
        for t in set(q):
            if t not in tf:
                continue
            idf = math.log(1 + (total - self.df[t] + 0.5) / (self.df[t] + 0.5))
            s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * n / self.avg))
        return s

    def rank(self, q: list[str]) -> list[tuple[float, dict]]:
        scored = [(self.score(q, i), u) for i, u in enumerate(self.units)]
        return sorted(scored, key=lambda x: -x[0])


def _expand(q: str, glossary: dict[str, str]) -> list[str]:
    base = tokens(q)
    extra = [t for w in base for t in tokens(glossary.get(w, ""))]
    return base + extra


def _pick(kind: str | None, sent: str) -> str | None:
    vs = [v for k, v in values(sent) if k == kind]
    return vs[0] if vs else None


def _doc_units(secs: list[dict]) -> list[dict]:
    by: dict[str, dict] = {}
    for s in secs:
        d = by.setdefault(s["doc"], {"doc": s["doc"], "status": s["status"], "text": "", "sections": []})
        d["text"] += " " + s["text"]
        d["sections"].append(s)
    return list(by.values())


def v1(c: dict, question: str) -> dict:
    kind = question_kind(question)
    idx = Index(c["docs"], _doc_units(sections_of(c["docs"])))
    top = idx.rank(tokens(question))[0][1]
    for s in top["sections"]:
        for sent in sentences(s["text"]):
            a = _pick(kind, sent)
            if a:
                return {"answer": a, "section": s["id"], "doc": s["doc"], "status": s["status"],
                        "trace": f"best document {top['doc']}; first {kind} value in it"}
    return {"answer": None, "section": None, "doc": top["doc"], "status": top["status"], "trace": "no value found"}


def v2(c: dict, question: str) -> dict:
    kind = question_kind(question)
    secs = sections_of(c["docs"])
    idx = Index(c["docs"], [{**s, "text": s["heading"] + ". " + s["text"]} for s in secs])
    sc, top = idx.rank(tokens(question))[0]
    for sent in sentences(top["text"]):
        a = _pick(kind, sent)
        if a:
            return {"answer": a, "section": top["id"], "doc": top["doc"], "status": top["status"],
                    "trace": f"best section {top['id']} (score {sc:.1f}); first {kind} value in it"}
    return {"answer": None, "section": top["id"], "doc": top["doc"], "status": top["status"], "trace": "no value found"}


def v3(c: dict, question: str) -> dict:
    kind = question_kind(question)
    units = [{"section": s["id"], "doc": s["doc"], "status": s["status"], "text": sent}
             for s in sections_of(c["docs"]) if s["status"] == "current" for sent in sentences(s["text"])]
    idx = Index(c["docs"], units)
    q = _expand(question, c.get("glossary", {}))
    ranked = [(sc, u) for sc, u in idx.rank(q) if _pick(kind, u["text"])]
    if not ranked or ranked[0][0] < DECLINE_BELOW:
        sc = ranked[0][0] if ranked else 0.0
        return {"answer": None, "section": None, "doc": None, "status": None, "declined": True,
                "trace": f"declined: best {kind} sentence scored {sc:.1f} (needs {DECLINE_BELOW})"}
    sc, u = ranked[0]
    return {"answer": _pick(kind, u["text"]), "section": u["section"], "doc": u["doc"], "status": u["status"],
            "trace": f"best sentence in {u['section']} (score {sc:.1f})"}


RUN = {"v1": v1, "v2": v2, "v3": v3}


def judge(item: dict, out: dict) -> tuple[bool, str]:
    """Pass/fail for one item plus the cause class when it fails."""
    if not item["answerable"]:
        return (True, "ok") if out["answer"] is None else (False, "answered_unanswerable")
    if out["answer"] is None:
        return False, "declined_answerable"
    right_value = norm(out["answer"]) == norm(item["answer"])
    right_section = out["section"] in item["sources"]
    if right_value and right_section:
        return True, "ok"
    if out["status"] != "current":
        return False, "stale_revision"
    if not right_section:
        return False, "wrong_section"
    return False, "wrong_value"


def run_workflow(c: dict, items: list[dict], wf: str, only_gating: bool = True) -> list[dict[str, Any]]:
    rows = []
    for it in items:
        if only_gating and not it["gating"]:
            continue
        out = RUN[wf](c, it["question"])
        ok, cause = judge(it, out)
        rows.append({"id": it["id"], "question": it["question"], "kind": it["kind"], "origin": it["origin"],
                     "answerable": it["answerable"], "gold": it["answer"], "gold_sources": it["sources"],
                     "answer": out["answer"], "section": out["section"], "pass": ok, "cause": cause,
                     "trace": out["trace"]})
    return rows
