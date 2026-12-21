import math
import re

from .data import EVAL_SET, KB


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def bm25_rank(query: str, docs=KB, k1: float = 1.5, b: float = 0.75) -> list[dict]:
    toks = {i: tokenize(t) for i, t in docs}
    avg = sum(len(v) for v in toks.values()) / len(toks)
    n = len(docs)
    out = []
    for doc_id, text in docs:
        d, s = toks[doc_id], 0.0
        for q in set(tokenize(query)):
            df = sum(1 for v in toks.values() if q in v)
            if not df:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            tf = d.count(q)
            s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / avg))
        out.append({"id": doc_id, "text": text, "score": round(s, 4)})
    return sorted(out, key=lambda r: (-r["score"], r["id"]))


def mrr(rank_fn, eval_set=EVAL_SET) -> float:
    total = 0.0
    for q, want in eval_set:
        ids = [r["id"] for r in rank_fn(q)]
        total += 1 / (ids.index(want) + 1)
    return round(total / len(eval_set), 3)


def run_demo(query: str) -> dict:
    ranked = bm25_rank(query)
    return {"query": query, "ranked": ranked[:4], "mrr_on_eval_set": mrr(bm25_rank), "eval_questions": len(EVAL_SET)}
