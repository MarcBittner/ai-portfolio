from __future__ import annotations

import copy
import math
import re
from collections import Counter
from datetime import date
from typing import Any

from .data import AS_OF, DOCS, FACTS, ROLES, SOURCES

STOP = {
    "a", "an", "the", "of", "to", "is", "are", "do", "does", "can",
    "i", "my", "you", "your", "we", "our", "for", "in", "on", "at",
    "and", "or", "it", "be", "how", "what", "who", "when", "this", "that",
    "with", "by", "from", "as",
}
SYN = {"keep": "retain", "kept": "retain", "retained": "retain", "retention": "retain", "store": "retain", "stored": "retain",
       "refunds": "refund", "approves": "approval", "approve": "approval", "approvals": "approval", "approved": "approval"}


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        w = SYN.get(w, w)
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        w = SYN.get(w, w)
        if w not in STOP:
            out.append(w)
    return out


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+", text) if s.strip()]


TAXONOMY = {"billing": ["refund", "invoice", "payment"], "certificates": ["certificate", "export", "retain"],
            "security": ["break-glass", "vault", "security"], "renewals": ["renewal", "contract", "discount"]}


def tags_for(text: str) -> list[str]:
    low = text.lower()
    return sorted(t for t, ws in TAXONOMY.items() if any(w in low for w in ws))


class Knowledge:
    def __init__(self) -> None:
        self.docs = copy.deepcopy(DOCS)
        self.sources = {s["id"]: s for s in SOURCES}
        self.reindex()

    def reindex(self) -> None:
        self.chunks = []
        for d in self.docs:
            for i, s in enumerate(sentences(d["text"])):
                self.chunks.append({"doc": d["id"], "source": d["source"], "ord": i, "text": s,
                                    "tags": tags_for(s + " " + d["title"]), "tok": Counter(tokens(s + " " + d["title"]))})
        df: Counter[str] = Counter()
        for c in self.chunks:
            df.update(c["tok"].keys())
        n = len(self.chunks)
        self.idf = {t: math.log(1 + n / v) for t, v in df.items()}

    def doc(self, doc_id: str) -> dict[str, Any]:
        return next(d for d in self.docs if d["id"] == doc_id)

    def visible(self, role: str, chunk: dict[str, Any]) -> bool:
        return self.sources[chunk["source"]]["audience"] in ROLES[role]["sees"]

    def source_status(self, sid: str) -> dict[str, Any]:
        s = self.sources[sid]
        due = date.fromisoformat(s["review"])
        return {**s, "overdue": due < AS_OF, "days_to_review": (due - AS_OF).days,
                "docs": [d["id"] for d in self.docs if d["source"] == sid]}

    def doc_stale(self, doc_id: str) -> bool:
        return (AS_OF - date.fromisoformat(self.doc(doc_id)["updated"])).days > 365

    def fact_of(self, text: str) -> tuple[str, str] | None:
        for key, rx in FACTS.items():
            m = re.search(rx, text, re.I)
            if m:
                return key, m.group(1)
        return None

    def conflicts(self) -> list[dict[str, Any]]:
        seen: dict[str, dict[str, list[str]]] = {}
        for c in self.chunks:
            f = self.fact_of(c["text"])
            if f:
                seen.setdefault(f[0], {}).setdefault(f[1], []).append(c["doc"])
        return [{"fact": k, "values": {v: sorted(set(ds)) for v, ds in vals.items()}}
                for k, vals in seen.items() if len(vals) > 1]

    def search(self, query: str, role: str, k: int = 4, permissions: bool = True) -> list[dict[str, Any]]:
        q = Counter(tokens(query))
        scored = []
        for c in self.chunks:
            if permissions and not self.visible(role, c):
                continue
            s = sum(self.idf.get(t, 0) * min(n, 1) for t, n in q.items() if t in c["tok"])
            if s > 0:
                scored.append((s, c))
        scored.sort(key=lambda x: -x[0])
        top = scored[0][0] if scored else 0
        return [{"doc": c["doc"], "source": c["source"], "text": c["text"], "score": round(s, 2), "tags": c["tags"]}
                for s, c in scored[:k] if s >= 0.5 * top and s >= 2.5]

    def answer(self, query: str, role: str, guards: dict[str, bool] | None = None) -> dict[str, Any]:
        g = {"permissions": True, "conflicts": True, **(guards or {})}
        hits = self.search(query, role, permissions=g["permissions"])
        if not hits:
            return {"status": "no_source", "hits": [], "reason": "no document this role may read answers the question"}
        facts: dict[str, set[str]] = {}
        for h in hits:
            f = self.fact_of(h["text"])
            if f:
                facts.setdefault(f[0], set()).add(f[1])
        clash = {k: sorted(v) for k, v in facts.items() if len(v) > 1}
        if clash and g["conflicts"]:
            return {"status": "conflict", "hits": hits, "conflict": clash,
                    "reason": "permitted sources disagree: " + "; ".join(f"{k} = {' vs '.join(v)}" for k, v in clash.items())}
        picked, used = [], set()
        for h in hits:
            if h["doc"] not in used or len(picked) < 2:
                picked.append(h)
                used.add(h["doc"])
            if len(picked) == 2:
                break
        return {"status": "answer", "hits": picked, "text": " ".join(h["text"] for h in picked)}

    def apply_change(self, doc_id: str, text: str, updated: str) -> None:
        d = self.doc(doc_id)
        d["text"], d["updated"] = text, updated
        self.reindex()

    def has_sentence(self, doc_id: str, text: str) -> bool:
        return any(c["doc"] == doc_id and c["text"] == text for c in self.chunks)
