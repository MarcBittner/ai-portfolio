"""Plan -> hybrid retrieve -> noise filters (each drop carries a reason) -> sentence rerank."""

import hashlib
import math
import re
from collections import Counter
from datetime import date
from itertools import pairwise

from noisecut import gateway
from noisecut.corpus import NOW, PAGES, Page
from noisecut.text import content_stems, norm, stem

DIM, RRF_K = 256, 60
COVER_MIN = 0.5
PASSAGE_MIN = 0.6
DUP_JACCARD = 0.5
SPAM_MIN = 0.6
STALE_DAYS = 730

SYN = {"fly": ["flight", "airline", "aircraft", "plane"], "smell": ["odor", "scent"],
       "outage": ["power"], "restart": ["reset"], "lithium": ["battery"],
       "bank": ["battery"], "nail": [], "polish": ["acetone"]}
SYN = {stem(k): [stem(x) for x in v] for k, v in SYN.items()}

SPAM_PHRASES = ("buy now", "discount code", "as an amazon associate", "click here",
                "best deals", "qualifying purchases", "cheap")
_SENT = re.compile(r"\S.*?(?:[.!?](?=\s|$)|$)")

PLAN_SYSTEM = ('Rewrite the search query into at most 2 alternative short queries (under 8 words '
               'each) that a search engine could match. JSON only: {"queries":["...","..."]}.')


class Doc:
    def __init__(self, p: Page) -> None:
        self.p = p
        self.stems = content_stems(p.title + " " + p.body)
        self.tf = Counter(self.stems)
        self.set = set(self.stems)
        self.sents = [(m.start(), m.end()) for m in _SENT.finditer(p.body)]
        self.vec = _embed(p.title + " " + p.body)
        sh = [" ".join(t) for t in zip(*(content_stems(p.body)[i:] for i in range(3)), strict=False)]
        self.shingles = set(sh)


def _embed(text: str) -> list[float]:
    toks = content_stems(text)
    vec = [0.0] * DIM
    for f in toks + [f"{a}_{b}" for a, b in pairwise(toks)]:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
        vec[h % DIM] += 1.0 if (h >> 40) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in vec))
    return [x / n for x in vec] if n else vec


def _days(d: str) -> int:
    return (date.fromisoformat(NOW) - date.fromisoformat(d)).days


class Engine:
    def __init__(self) -> None:
        self.docs = [Doc(p) for p in PAGES]
        self.avg = sum(len(d.stems) for d in self.docs) / len(self.docs)
        self.df: Counter = Counter()
        for d in self.docs:
            self.df.update(d.set)

    def bm25(self, query: str, k1: float = 1.5, b: float = 0.75) -> list[float]:
        n = len(self.docs)
        out = [0.0] * n
        for t in set(content_stems(query)):
            df = self.df.get(t, 0)
            if not df:
                continue
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            for i, d in enumerate(self.docs):
                f = d.tf.get(t, 0)
                if f:
                    out[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(d.stems) / self.avg))
        return out

    def dense(self, query: str) -> list[float]:
        q = _embed(query)
        return [sum(a * b for a, b in zip(q, d.vec, strict=True)) for d in self.docs]

    def hybrid_rank(self, queries: list[str]) -> list[float]:
        fused = [0.0] * len(self.docs)
        for q in queries:
            for scores in (self.bm25(q), self.dense(q)):
                order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
                for rank, i in enumerate(order):
                    fused[i] += 1.0 / (RRF_K + rank + 1)
        return fused

    def baseline(self, query: str, k: int = 5) -> list[Page]:
        s = self.bm25(query)
        order = sorted(range(len(s)), key=lambda i: (-s[i], i))
        return [self.docs[i].p for i in order[:k] if s[i] > 0]


def matched(qstems: list[str], have: set[str]) -> int:
    return sum(1 for t in qstems if t in have or any(x in have for x in SYN.get(t, ())))


def coverage(qstems: list[str], have: set[str]) -> float:
    return matched(qstems, have) / len(qstems) if qstems else 0.0


def spam_score(d: Doc) -> tuple[float, list[str]]:
    why, s = [], 0.0
    top = d.tf.most_common(1)[0][1] / max(1, len(d.stems))
    if top > 0.12:
        s += 0.4
        why.append(f"one word is {top:.0%} of the text")
    text = norm(d.p.title + " " + d.p.body)
    hits = [p for p in SPAM_PHRASES if p in text]
    if hits:
        s += 0.4 if len(hits) >= 2 else 0.2
        why.append("sales phrases: " + ", ".join(hits[:3]))
    if re.match(r"(top \d+|best)\b", d.p.title.lower()) or re.search(
            r"\b(deals?|cheap|discount)\b", d.p.title.lower()):
        s += 0.3
        why.append("title is a sales headline")
    if len(d.set) / max(1, len(d.stems)) < 0.5:
        s += 0.2
        why.append("very few distinct words")
    return s, why


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def plan(query: str, provider: str, visitor: str = "") -> dict:
    qs = content_stems(query)
    alt = " ".join(dict.fromkeys(qs))
    syn = " ".join(dict.fromkeys(qs + [x for t in qs for x in SYN.get(t, ())]))
    offline = [query, alt] + ([syn] if syn != alt else [])
    res = {"queries": list(dict.fromkeys(offline)), "source": "rules", "provider":
           {"tier": "offline", "label": "Rule-based planner (no model)."}}
    if provider != "gateway":
        return res
    r = gateway.chat(PLAN_SYSTEM, query, 60, visitor)
    if not r or not r["text"]:
        res["provider"] = {"tier": "offline", "label": (r or {}).get("label") or
                           "Gateway unreachable; rule-based planner used."}
        return res
    obj = gateway.parse_json(r["text"])
    qsl = obj.get("queries") if obj else re.split(r"[\n?.]+", r["text"])
    ok = [x.strip(" \"-*") for x in qsl if isinstance(x, str) and 2 <= len(x.strip(" \"-*").split()) <= 8
          and len(x.strip()) <= 80] if isinstance(qsl, list) else []
    if not ok:
        res["provider"] = {"tier": r["tier"], "label": "Model plan was unusable; "
                           "rule-based planner used."}
        return res
    res["queries"] = list(dict.fromkeys([query, *ok[:2], res["queries"][1]]))
    res["source"] = "model"
    res["provider"] = {"tier": r["tier"], "label": r["label"]}
    return res


def best_sentences(d: Doc, qstems: list[str]) -> list[dict]:
    out = []
    for s, e in d.sents:
        have = set(content_stems(d.p.body[s:e]))
        out.append({"start": s, "end": e, "text": d.p.body[s:e], "cover": coverage(qstems, have)})
    return sorted(out, key=lambda x: (-x["cover"], x["start"]))


def search(eng: Engine, query: str, provider: str = "offline", visitor: str = "") -> dict:
    qstems = list(dict.fromkeys(content_stems(query)))
    pl = plan(query, provider, visitor)
    fused = eng.hybrid_rank(pl["queries"])
    top = max(fused) or 1.0
    found = [i for i in sorted(range(len(fused)), key=lambda i: (-fused[i], i))
             if matched(qstems, eng.docs[i].set) >= 2 and coverage(qstems, eng.docs[i].set) >= COVER_MIN]
    dropped: list[dict] = []

    def drop(i: int, kind: str, reason: str) -> None:
        p = eng.docs[i].p
        dropped.append({"id": p.id, "site": p.site, "title": p.title, "date": p.date,
                        "kind": kind, "reason": reason})

    alive = []
    for i in found:
        sc, why = spam_score(eng.docs[i])
        if sc >= SPAM_MIN:
            drop(i, "spam", f"SEO/affiliate page (score {sc:.1f}): " + "; ".join(why))
        else:
            alive.append(i)

    canon: list[int] = []
    for i in sorted(alive, key=lambda i: (eng.docs[i].p.date, i)):
        twin = next((c for c in canon
                     if jaccard(eng.docs[i].shingles, eng.docs[c].shingles) >= DUP_JACCARD), None)
        if twin is None:
            canon.append(i)
        else:
            j = jaccard(eng.docs[i].shingles, eng.docs[twin].shingles)
            drop(i, "duplicate", f"{j:.0%} the same text as {eng.docs[twin].p.site} "
                 f"({eng.docs[twin].p.date}), the earlier copy")
    alive = [i for i in alive if i in canon]

    fresh = [i for i in alive if _days(eng.docs[i].p.date) <= STALE_DAYS]
    kept = []
    for i in alive:
        age = _days(eng.docs[i].p.date)
        if age > STALE_DAYS and fresh:
            drop(i, "stale", f"{age // 365} years old; {len(fresh)} newer pages cover the topic")
        else:
            kept.append(i)

    ranked = []
    for i in kept:
        sents = best_sentences(eng.docs[i], qstems)
        best = sents[0]["cover"] if sents else 0.0
        if best < PASSAGE_MIN:
            drop(i, "offtopic", f"no sentence covers the question (best {best:.0%})")
            continue
        support = sum(s["cover"] >= 0.5 for s in sents) / max(1, len(sents))
        score = 0.4 * best + 0.2 * support + 0.4 * fused[i] / top
        ranked.append((score, i, sents[:2]))
    ranked.sort(key=lambda r: (-r[0], r[1]))

    results = []
    for n, (score, i, sents) in enumerate(ranked, 1):
        p = eng.docs[i].p
        results.append({"n": n, "id": p.id, "site": p.site, "title": p.title, "date": p.date,
                        "score": round(score, 3), "passages": sents})
    return {"query": query, "plan": pl, "found": len(found), "kept": len(results),
            "dropped": sorted(dropped, key=lambda d: d["id"]), "results": results,
            "funnel": dict(Counter(d["kind"] for d in dropped)),
            "status": "answered" if results else "abstained"}
