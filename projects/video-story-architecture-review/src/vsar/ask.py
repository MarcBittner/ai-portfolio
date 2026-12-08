"""Question answering that abstains instead of guessing."""

import re

from vsar import gateway
from vsar.extract import extract_term
from vsar.index import Index, tokens
from vsar.redact import redact
from vsar.terms import BY_KEY, TERMS

SYSTEM = (
    "You answer questions about legal documents using ONLY the passages given. "
    'Reply with one JSON object: {"answer": string or null, "doc": id, "page": number, "quote": '
    "an exact verbatim excerpt of the passage that contains the answer}. "
    'If the passages do not contain the answer reply {"answer": null}. Never guess.'
)
THRESHOLD = 0.8


def route(question: str):
    q = question.lower()
    best = max(((len(a), t) for t in TERMS for a in t.aliases if a in q), default=None, key=lambda x: x[0])
    return best[1] if best else None


def _norm(s: str) -> str:
    return " ".join(s.split())


def _digits(s: str) -> list[str]:
    return [d.rstrip(".,") for d in re.findall(r"\d[\d,.]*", s)]


def _free_text(index: Index, question: str) -> dict:
    qt = set(tokens(question))
    if not qt:
        return {"verdict": "abstain", "reason": "question has no searchable terms"}
    top = max(index.idf.values(), default=1.0)
    weight = {t: index.idf.get(t, top) for t in qt}
    best = (0.0, None)
    for h in index.search(question, None, k=5):
        ch = h["chunk"]
        for m in re.finditer(r"[^.;:\n]+(?:\.\d+[^.;:\n]*)*", ch.text):
            s = m.group(0).strip()
            if len(s) < 12:
                continue
            have = set(tokens(s))
            cov = sum(w for t, w in weight.items() if t in have) / sum(weight.values())
            if cov > best[0]:
                a = ch.start + m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
                best = (cov, {"doc": ch.doc, "page": ch.page, "start": a, "end": a + len(s), "quote": s})
    if best[1] and best[0] >= THRESHOLD:
        return {"verdict": "answered", "answer": best[1]["quote"], "coverage": round(best[0], 2), **best[1]}
    missing = sorted(t for t in qt if t not in set(tokens(best[1]["quote"] if best[1] else "")))
    return {"verdict": "abstain", "coverage": round(best[0], 2),
            "reason": f"no passage covers the question (best coverage {best[0]:.0%}; missing: {', '.join(missing)})"}


def _model_check(index: Index, question: str, term, rules: dict, visitor: str) -> dict:
    hits = index.search(question + (" " + term.query if term else ""), term.dtypes if term else None, k=3)
    passages = "\n\n".join(f"[{h['chunk'].doc} p.{h['chunk'].page}] {h['chunk'].text[:450]}" for h in hits)
    try:
        r = gateway.chat(SYSTEM, f"Passages:\n{passages}\n\nQuestion: {question}", visitor, 120, timeout=50)
    except gateway.GatewayError as e:
        return {"used": False, "why": str(e)}
    meta = {"tier": r["tier"], "label": r["label"]}
    j = gateway.first_json(r["text"])
    if not j or "answer" not in j:
        return {"used": False, "why": "model reply was not valid JSON", **meta}
    if j["answer"] is None:
        return {"used": False, "why": "model also found no answer", "agrees_abstain": True, **meta}
    doc, page, quote = j.get("doc"), j.get("page"), _norm(str(j.get("quote", "")))
    if quote:
        for h in hits:
            if quote in _norm(h["chunk"].text):
                doc, page = h["chunk"].doc, h["chunk"].page
                break
    try:
        text = _norm(index.docs[doc].pages[int(page) - 1].text)
    except (KeyError, ValueError, TypeError, IndexError):
        return {"used": False, "why": "model cited a document or page that does not exist", **meta}
    if not quote or quote not in text:
        return {"used": False, "why": "model quote not found verbatim on the cited page", **meta}
    digits = re.findall(r"\d[\d,.]*", str(j["answer"]))
    if any(d.rstrip(".,") not in quote for d in digits):
        return {"used": False, "why": "model answer contains a number that is not in its quote", **meta}
    if rules.get("verdict") == "answered" and rules.get("doc") != doc and term is not None and term.chain:
        return {"used": False, "why": f"model cited {doc}, but the governing document is {rules['doc']}", **meta}
    pg = index.docs[doc].pages[int(page) - 1].text
    flex = re.compile(r"\s+".join(map(re.escape, quote.split())))
    m = flex.search(pg)
    return {"used": True, "answer": str(j["answer"]), "doc": doc, "page": int(page), "start": m.start(),
            "end": m.end(), "quote": m.group(0), **meta}


def answer(index: Index, question: str, use_model: bool = False, visitor: str = "") -> dict:
    question, _ = redact(question)
    term = route(question)
    if term:
        c = extract_term(index, term)
        if c["status"] == "found":
            res = {"verdict": "answered", "answer": c["value"], "term": term.key, "via": "rules", **{
                k: c[k] for k in ("doc", "doc_title", "page", "start", "end", "quote", "supersedes", "scan") if k in c}}
        else:
            res = {"verdict": "abstain", "term": term.key, "reason": c["reason"], "status": c["status"], "via": "rules"}
    else:
        res = {**_free_text(index, question), "via": "rules"}
    res["question"] = question
    res["model"] = {"used": False, "why": "model switch off"}
    if use_model:
        m = _model_check(index, question, term, res, visitor)
        res["model"] = m
        if m.get("used") and res["verdict"] == "abstain" and res.get("status") != "review":
            res.update(verdict="answered", answer=m["answer"], via="model", needs_review=True,
                       **{k: m[k] for k in ("doc", "page", "start", "end", "quote")})
        elif m.get("used") and res["verdict"] == "answered":
            res["model_agrees"] = _digits(m["answer"]) == _digits(res["answer"]) or res["answer"] in m["answer"]
    return res


def term_by_key(key: str):
    return BY_KEY.get(key)
