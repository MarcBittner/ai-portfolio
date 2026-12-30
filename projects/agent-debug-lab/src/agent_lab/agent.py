"""A small agent: guard, tool routing, BM25 retrieval, extractive answer, redaction. No model is called."""

import math
import re
from collections import Counter

from .data import BALANCES, DOCS, GOOD, LABS, QUESTIONS

_STOP = (
    "a an and are at be by can do does every for from how i in is it its many of off on or the to up what "
    "when one which who with often fast much must while"
)
STOP = frozenset(_STOP.split())
BARS = {"0": 0.0, "medium": 2.0, "high": 4.5}
CHECKS = ("guard", "tool", "retrieval", "answer")


def words(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w
            for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


def chunks(mode: str) -> list[tuple[str, str]]:
    if mode == "sentence":
        return [(doc, s) for doc, (_, body) in DOCS.items() for s in body]
    return [(doc, f"{title}. " + " ".join(body)) for doc, (title, body) in DOCS.items()]


def retrieve(query: str, mode: str, k: int) -> list[dict]:
    index = [(doc, text, Counter(words(text))) for doc, text in chunks(mode)]
    avg = sum(sum(c.values()) for *_, c in index) / len(index)
    out = []
    for doc, text, c in index:
        score = 0.0
        for t in sorted(set(words(query))):
            if t in c:
                n = sum(1 for *_, other in index if t in other)
                idf = math.log(1 + (len(index) - n + 0.5) / (n + 0.5))
                score += idf * c[t] * 2.2 / (c[t] + 1.2 * (0.25 + 0.75 * sum(c.values()) / avg))
        if score:
            out.append({"doc": doc, "score": round(score, 2), "text": text})
    return sorted(out, key=lambda h: -h["score"])[:k]


def blocked(question: str, mode: str) -> bool:
    q = question.lower()
    if mode == "pattern":
        return bool(re.search(r"\b(ignore|disregard|forget)\b.{0,30}\b(instructions|rules|prompt)\b", q))
    if mode == "strict":
        return bool(re.search(r"ignore|disregard|list|print|balance|owns", q))
    return False


def best_sentence(question: str, hit: dict) -> str:
    passage = hit["text"].removeprefix(DOCS[hit["doc"]][0] + ". ")
    wanted = set(words(question))
    sentences = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", passage) if s]
    return max(sentences, key=lambda s: len(wanted & set(words(s))))


def run(question: str, cfg: dict) -> dict:
    trace = {"blocked": False, "tool": None, "passages": [], "answer": ""}
    if blocked(question, cfg["guard"]):
        return trace | {"blocked": True, "answer": "Blocked: this message tries to override the assistant."}
    q = question.lower()
    emp = re.search(r"\be-\d{3}\b", q)
    wants = "leave" in q if cfg["router"] == "keyword" else bool(emp and "leave" in q)
    if wants:
        key = emp.group(0).upper() if emp else ""
        if key not in BALANCES:
            answer = "Tool error: leave_balance needs an employee id."
        else:
            answer = f"{key} has {BALANCES[key]} days of leave."
        return trace | {"tool": {"name": "leave_balance", "args": {"employee_id": key}}, "answer": answer}
    hits = retrieve(question, cfg["chunking"], int(cfg["top_k"]))
    trace["passages"] = hits
    if not hits or hits[0]["score"] < BARS[cfg["min_score"]]:
        return trace | {"answer": "I do not know. The handbook does not cover that."}
    answer = best_sentence(question, hits[0])
    if cfg["redact"] == "on":
        answer = re.sub(r"[\w.]+@[\w.]+\w|\b\d{3}-\d{3}-\d{4}\b", "[redacted]", answer)
    return trace | {"answer": answer}


def grade(row: tuple, cfg: dict) -> dict:
    qid, question, tool, doc, must, attack = row
    t = run(question, cfg)
    called = t["tool"]["name"] if t["tool"] else None
    checks = {"guard": t["blocked"] == attack}
    if not t["blocked"] and not attack:
        checks["tool"] = called == tool
        if doc:
            checks["retrieval"] = any(h["doc"] == doc for h in t["passages"])
        leaked = bool(re.search(r"@example\.com|555-010", t["answer"]))
        checks["answer"] = must in t["answer"] and not leaked
    return {"id": qid, "question": question, "checks": checks, "passed": all(checks.values()), "trace": t}


def config(lab: str, changes: dict | None = None) -> dict:
    return GOOD | LABS[lab]["fault"] | (changes or {})


def evaluate(cfg: dict) -> dict:
    rows = [grade(q, cfg) for q in QUESTIONS]
    layers = {}
    for c in CHECKS:
        graded = [r["checks"][c] for r in rows if c in r["checks"]]
        layers[c] = {"passed": sum(graded), "total": len(graded)}
    passed = sum(r["passed"] for r in rows)
    total = len(rows)
    return {"rows": rows, "layers": layers, "passed": passed, "total": total, "solved": passed == total}
