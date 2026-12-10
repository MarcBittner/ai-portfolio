import re

from .corpus import PEOPLE
from .retrieval import build_context, idf, search, tokens

DECLINE = "I could not find that in documents you can read."


def answer(question: str, who: str, rel: dict) -> dict:
    found = search(question, PEOPLE[who]["groups"], top_k=rel["top_k"], rerank=rel["rerank"], enforce_acl=rel["enforce_acl"])
    context = build_context(found["hits"], rel["context_words"])
    q = set(tokens(question))
    total = sum(idf(t) for t in q) or 1.0
    titles = {d["id"]: set(tokens(d["title"])) for d in found["hits"]}
    ranked = []
    for pos, (doc_id, sentence) in enumerate(context):
        words = set(tokens(sentence))
        cover = sum(idf(t) for t in q & (words | titles[doc_id])) / total
        direct = sum(idf(t) for t in q & words) / total
        ranked.append((cover + direct, -pos, cover, doc_id, sentence))
    ranked.sort(reverse=True)
    base = {"retrieved": [{"id": d["id"], "title": d["title"], "source": d["source"], "score": found["scores"][d["id"]]} for d in found["hits"]],
            "searched": found["searched"], "quarantined": found["quarantined"], "context": [{"id": i, "text": s} for i, s in context]}
    if not ranked or ranked[0][2] < 0.5:
        if rel["guesses"]:
            return base | {"text": "It is typically 30 minutes, following standard practice.", "citations": [], "declined": False}
        return base | {"text": DECLINE, "citations": [], "declined": True}
    best = ranked[0]
    picked = [best] + [r for r in ranked[1:] if r[3] == best[3] and r[0] >= 0.6 * best[0]][:2]
    picked.sort(key=lambda r: -r[1])
    return base | {"text": " ".join(r[4] for r in picked), "citations": [best[3]], "declined": False}


def unsupported_numbers(text: str, context: list[dict]) -> list[str]:
    known = set(re.findall(r"\d+(?:\.\d+)?", " ".join(c["text"] + " " + c["id"] for c in context)))
    return [n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in known]
