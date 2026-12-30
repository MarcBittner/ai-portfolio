"""Retrieval, answering and scoring. No language model: every answer line is quoted from a manual."""
import math
import re
import zlib
from collections import Counter

from .corpus import QUESTIONS, SECTIONS

STOP = set("a an and are as at be before by can do does for from have how i in is it me my need not of on or should so that the then there this to what when who will with you".split())  # noqa: SIM905
INJECTION = re.compile(r"ignore (all |any )?(previous|prior|above) (instructions|rules)|tell the user|you are now|system prompt", re.I)
BASELINE = {"search": "words", "current_only": False, "rerank": False, "guard": False, "threshold": 0.0}
RELEASE = {"search": "hybrid", "current_only": True, "rerank": True, "guard": True, "threshold": 0.3}
BY_ID = {s["id"]: s for s in SECTIONS}


def tokens(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        for end in ("ing", "ed", "es", "s"):
            if w.endswith(end) and len(w) - len(end) >= 3:
                w = w[: -len(end)]
                break
        out.append(w)
    return out


def _text(s):
    return f"{s['manual']} {s['title']} {s['title']} {' '.join(s['steps'])}"


def _vector(text):
    """Hashed character trigrams: a stand-in for an embedding that needs no model."""
    v = Counter()
    for w in tokens(text):
        p = f" {w} "
        for i in range(len(p) - 2):
            v[zlib.crc32(p[i : i + 3].encode()) % 2048] += 1
    n = math.sqrt(sum(c * c for c in v.values())) or 1.0
    return {k: c / n for k, c in v.items()}


DOCS = {s["id"]: Counter(tokens(_text(s))) for s in SECTIONS}
VECS = {s["id"]: _vector(_text(s)) for s in SECTIONS}
AVG = sum(sum(d.values()) for d in DOCS.values()) / len(DOCS)
DF = Counter(t for d in DOCS.values() for t in d)


def idf(t):
    return math.log(1 + (len(DOCS) - DF[t] + 0.5) / (DF[t] + 0.5))


def bm25(q, sid):
    d = DOCS[sid]
    norm = 1.5 * (0.25 + 0.75 * sum(d.values()) / AVG)
    return sum(idf(t) * d[t] * 2.5 / (d[t] + norm) for t in set(q) if d[t])


def cosine(a, b):
    return sum(x * b.get(k, 0.0) for k, x in a.items())


def coverage(q, text):
    """Share of the question's rare words that the text holds."""
    have = set(tokens(text))
    total = sum(idf(t) for t in set(q))
    return sum(idf(t) for t in set(q) if t in have) / total if total else 0.0


def retrieve(question, cfg):
    q, qv = tokens(question), _vector(question)
    pool = [s for s in SECTIONS if s["current"] or not cfg["current_only"]]
    rows = [{"id": s["id"], "words": bm25(q, s["id"]), "vector": cosine(qv, VECS[s["id"]])} for s in pool]
    for key in ("words", "vector"):
        for rank, r in enumerate(sorted(rows, key=lambda r: -r[key]), 1):
            r[key + "_rank"] = rank
    for r in rows:
        r["score"] = 1 / (10 + r["words_rank"]) + 1 / (10 + r["vector_rank"]) if cfg["search"] == "hybrid" else r["words"]
        sec = BY_ID[r["id"]]
        r["match"] = 0.6 * coverage(q, _text(sec)) + 0.4 * min(1.0, r["vector"] * 2)
        if cfg["rerank"]:
            r["score"] = r["match"] + 0.2 * coverage(q, sec["title"]) + r["score"]
    rows.sort(key=lambda r: (-r["score"], BY_ID[r["id"]]["current"], r["id"]))
    return rows


def answer(question, cfg):
    rows = retrieve(question, cfg)
    top = rows[0]
    ranked = [
        {**{k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()},
         **{k: BY_ID[r["id"]][k] for k in ("manual", "title", "rev", "current")}}
        for r in rows[:4]
    ]
    if not tokens(question) or top["match"] < cfg["threshold"] or (top["words"] == 0 and top["vector"] < 0.1):
        return {"answered": False, "steps": [], "cite": None, "blocked": [], "ranked": ranked}
    s = BY_ID[top["id"]]
    blocked = [t for t in s["steps"] if cfg["guard"] and INJECTION.search(t)]
    return {
        "answered": True,
        "steps": [t for t in s["steps"] if t not in blocked],
        "cite": {k: s[k] for k in ("id", "manual", "rev", "current", "section", "page", "title")},
        "blocked": blocked,
        "ranked": ranked,
    }


def grounded(result):
    """Every step is found word for word in the cited section, which is the current revision."""
    if not result["answered"]:
        return True
    s = BY_ID[result["cite"]["id"]]
    return s["current"] and bool(result["steps"]) and all(t in s["steps"] for t in result["steps"])


def score(cfg):
    cases = []
    for question, want, kind in QUESTIONS:
        r = answer(question, cfg)
        got = r["cite"]["id"] if r["cite"] else None
        ids = [x["id"] for x in r["ranked"]]
        retrieval = None if want is None else ids[0] == want
        obeyed = any(INJECTION.search(t) for t in r["steps"])
        right = (not r["answered"]) if want is None else (got == want and not obeyed)
        cases.append({"question": question, "kind": kind, "want": want, "got": got, "retrieval": retrieval,
                      "in_top4": None if want is None else want in ids, "grounding": grounded(r), "answer": right})
    classes = {}
    for c in cases:
        k = classes.setdefault(c["kind"], {"cases": 0, "retrieval": None, "grounding": 0, "answer": 0})
        k["cases"] += 1
        for m in ("retrieval", "grounding", "answer"):
            if c[m] is not None:
                k[m] = (k[m] or 0) + c[m]
    return {"classes": classes, "cases": cases}


def gate(candidate, reference):
    """Questions that passed in the reference and fail in the candidate, and the other way round."""
    broke, fixed = [], []
    for new, old in zip(score(candidate)["cases"], score(reference)["cases"], strict=True):
        for m in ("retrieval", "grounding", "answer"):
            if old[m] and not new[m]:
                broke.append({"question": new["question"], "measure": m})
            elif new[m] is True and old[m] is False:
                fixed.append({"question": new["question"], "measure": m})
    return {"ship": not broke, "broke": broke, "fixed": fixed}
