"""BM25 retrieval. The access filter runs before ranking, so a document the caller cannot read
never reaches the ranked list, a snippet or a prompt."""

import math
from collections import Counter

from opsdesk import guard
from opsdesk.corpus import PRINCIPALS, Doc
from opsdesk.text import sentences, tokens

MIN_COVERAGE = 0.34


def _rank(docs: list[Doc], query: str) -> list[dict]:
    q = set(tokens(query))
    words = {t for t in q if not t.isdigit()} or q
    tfs = [Counter(tokens(f"{d.title} {d.title} {d.text}")) for d in docs]
    lens = [sum(t.values()) or 1 for t in tfs]
    avg = sum(lens) / len(lens)
    df: Counter = Counter()
    for tf in tfs:
        df.update(tf.keys())
    n = len(docs)
    out = []
    for d, tf, ln in zip(docs, tfs, lens, strict=True):
        s = 0.0
        for t in q:
            f = tf.get(t, 0)
            if f:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * ln / avg))
        cov = len(words & set(tf)) / max(1, len(words))
        out.append({"doc": d, "score": round(s, 3), "coverage": round(cov, 3)})
    out.sort(key=lambda r: (-r["score"], r["doc"].id))
    return out


def _snippet(doc: Doc, query: str) -> tuple[str, list[dict]]:
    q = set(tokens(query))
    kept, quarantined = [], []
    for s in sentences(doc.text):
        hit = guard.scan(s)
        if hit:
            quarantined.append({"id": doc.id, "rule": hit})
        else:
            kept.append(s)
    order = sorted(range(len(kept)), key=lambda i: (-len(q & set(tokens(kept[i]))), i))
    pick = sorted(order[:2])
    return " ".join(kept[i] for i in pick)[:360], quarantined


def search(docs: list[Doc], query: str, principal: str, limit: int = 3) -> dict:
    allowed = PRINCIPALS.get(principal)
    if allowed is None:
        raise ValueError(f"unknown principal {principal!r}; use one of {', '.join(PRINCIPALS)}")
    ranked = _rank(docs, query)
    visible = [r for r in ranked if r["doc"].project in allowed and r["score"] > 0
               and r["coverage"] >= MIN_COVERAGE]
    hidden = [r for r in ranked[:3] if r["doc"].project not in allowed
              and r["score"] > 0 and r["coverage"] >= MIN_COVERAGE]
    results, quarantined = [], []
    for r in visible[:limit]:
        snip, q = _snippet(r["doc"], query)
        quarantined += q
        if snip:
            results.append({"id": r["doc"].id, "title": r["doc"].title,
                            "project": r["doc"].project, "score": r["score"],
                            "coverage": r["coverage"], "snippet": snip})
    return {"principal": principal, "projects": list(allowed), "results": results,
            "withheld": len(hidden), "quarantined": quarantined}
