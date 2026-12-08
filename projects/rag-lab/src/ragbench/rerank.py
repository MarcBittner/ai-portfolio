from ragbench import llm
from ragbench.text import content_tokens

RERANKERS = ("none", "lexical", "llm")


def lexical_score(query: str, text: str) -> float:
    q = content_tokens(query)
    if not q:
        return 0.0
    body = content_tokens(text)
    bs = set(body)
    cover = sum(1 for t in set(q) if t in bs) / len(set(q))
    qb = {f"{a} {b}" for a, b in zip(q, q[1:], strict=False)}
    bb = {f"{a} {b}" for a, b in zip(body, body[1:], strict=False)}
    phrase = len(qb & bb) / len(qb) if qb else 0.0
    return 0.7 * cover + 0.3 * phrase


def _llm_scores(query: str, texts: list[str], provider: str | None) -> list[float] | None:
    prompt = (
        "Rate how well each passage answers the query, 0 to 10.\n"
        f"Query: {query}\n"
        + "\n".join(f"[{i}] {t}" for i, t in enumerate(texts))
        + '\nReply with JSON only: {"scores":[...]} with one number per passage.'
    )
    parsed, res = llm.complete_json(prompt, "You are a strict relevance judge.", provider)
    if res.provider == "mock" or not isinstance(parsed, dict):
        return None
    try:
        sc = [float(x) / 10.0 for x in parsed["scores"]]
    except (KeyError, TypeError, ValueError):
        return None
    return sc if len(sc) == len(texts) else None


def rerank(method: str, query: str, hits: list[tuple[int, float]], texts: list[str],
           provider: str | None = None) -> tuple[list[tuple[int, float]], str]:
    """Reorder candidate hits; returns the hits and the reranker actually applied."""
    if method == "none" or len(hits) < 2:
        return hits, "none"
    cand = [texts[i] for i, _ in hits]
    used = "lexical"
    scores = None
    if method == "llm":
        scores = _llm_scores(query, cand, provider)
        used = "llm" if scores is not None else "lexical"
    if scores is None:
        scores = [lexical_score(query, t) for t in cand]
    order = sorted(range(len(hits)), key=lambda j: (-scores[j], j))
    return [(hits[j][0], scores[j]) for j in order], used

