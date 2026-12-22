import re

from .retrieval import Index, rewrite, tokens

# Below these the evidence is judged too weak to answer from.
MIN_COVERAGE = 0.34
MIN_COSINE = 0.45
CONFIGS = {"keyword": "Keyword only", "hybrid": "Hybrid (keyword + vector)", "full": "Hybrid, rerank, rewrite, follow references"}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+(?=[A-Z])", text) if s.strip()]


def strong(hit: dict) -> bool:
    return hit["coverage"] >= MIN_COVERAGE or (hit.get("cosine", 0) >= MIN_COSINE and hit["coverage"] >= 0.15)


def retrieve(index: Index, question: str, mode: str) -> tuple[list[dict], list[str], bool]:
    """Search, grade the evidence, and in the full mode rewrite or follow cross references before giving up."""
    hits = index.search(question, mode)
    trace = [f"search: {', '.join(h['id'] for h in hits) or 'nothing'}"]
    query = question
    if mode == "full":
        if not (hits and strong(hits[0])) and rewrite(question) != question:
            query = rewrite(question)
            hits = index.search(query, mode)
            trace.append(f"weak evidence, rewrote in policy words: {', '.join(h['id'] for h in hits)}")
        if hits and strong(hits[0]):
            for ref in index.by_id[hits[0]["id"]].refs:
                s = index.by_id[ref]
                hits = [h for h in hits if h["id"] != ref]
                hits.insert(1, {"id": ref, "title": s.title, "policy": s.policy, "followed_from": hits[0]["id"]})
                trace.append(f"{hits[0]['id']} points to {ref}, followed it")
    found = bool(hits) and strong(hits[0])
    trace.append("evidence accepted" if found else "evidence too weak, not answering")
    return hits, trace, found


def quote(index: Index, question: str, hits: list[dict]) -> list[dict]:
    """The answer is quoted policy sentences: the best two of the top section, plus one per followed reference."""
    query = set(tokens(rewrite(question)))
    out = []
    for n, hit in enumerate([hits[0]] + [h for h in hits[1:] if h.get("followed_from")]):
        all_ = sentences(index.by_id[hit["id"]].text)
        best = sorted(all_, key=lambda s: -sum(index.idf.get(t, 0) for t in query & set(tokens(s))))[: 2 if n == 0 else 1]
        out += [{"section": hit["id"], "text": s} for s in all_ if s in best]
    return out


def ask(index: Index, question: str, mode: str = "full") -> dict:
    hits, trace, found = retrieve(index, question, mode)
    return {
        "question": question,
        "found": found,
        "answer": quote(index, question, hits) if found else [],
        "hits": hits[:4],
        "trace": trace,
    }
