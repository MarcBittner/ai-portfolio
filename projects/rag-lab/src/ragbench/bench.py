import itertools
import time
from collections import OrderedDict
from dataclasses import asdict, dataclass

from ragbench import llm
from ragbench.chunking import chunk_corpus
from ragbench.corpus import Query, docs, queries
from ragbench.metrics import context_precision, hit_at_k, ndcg_at_k, reciprocal_rank
from ragbench.rerank import rerank
from ragbench.retrieval import Index, build_index, retrieve
from ragbench.text import est_tokens, sentences, token_f1, tokens

MAX_SWEEP = 24
DEPTH = 30
RERANK_DEPTH = 10
LLM_QUERY_CAP = 8
EST_USD_PER_MTOK = 0.25


@dataclass(frozen=True)
class Config:
    chunker: str = "recursive"
    chunk_size: int = 40
    overlap: int = 8
    embedder: str = "hash"
    retrieval: str = "hybrid"
    reranker: str = "none"
    k: int = 3

    def key(self) -> str:
        return (f"{self.chunker}-{self.chunk_size}/{self.overlap}|{self.embedder}|"
                f"{self.retrieval}|{self.reranker}|k{self.k}")


_INDEX_CACHE: OrderedDict[tuple, Index] = OrderedDict()


def get_index(cfg: Config, seed: int) -> Index:
    key = (cfg.chunker, cfg.chunk_size, cfg.overlap, cfg.embedder, seed)
    if key in _INDEX_CACHE:
        _INDEX_CACHE.move_to_end(key)
        return _INDEX_CACHE[key]
    idx = build_index(chunk_corpus(docs(), cfg.chunker, cfg.chunk_size, cfg.overlap),
                      cfg.embedder, seed)
    _INDEX_CACHE[key] = idx
    while len(_INDEX_CACHE) > 32:
        _INDEX_CACHE.popitem(last=False)
    return idx


def search(idx: Index, cfg: Config, query: str, provider: str | None = None):
    """Ranked (chunk_index, score) hits after the optional rerank stage."""
    hits = retrieve(idx, query, cfg.retrieval, DEPTH)
    head, tail = hits[:RERANK_DEPTH], hits[RERANK_DEPTH:]
    texts = [c.text for c in idx.chunks]
    head, used = rerank(cfg.reranker, query, head, texts, provider)
    return head + tail, used


def doc_ranking(idx: Index, hits: list[tuple[int, float]]) -> list[str]:
    seen: list[str] = []
    for i, _ in hits:
        d = idx.chunks[i].doc_id
        if d not in seen:
            seen.append(d)
    return seen


def extractive_answer(query: str, contexts: list[str]) -> str:
    qt = set(tokens(query))
    best, best_s = "", -1.0
    for ctx in contexts:
        for s in sentences(ctx):
            st = tokens(s)
            if not st:
                continue
            score = len(qt & set(st)) / (len(st) ** 0.5)
            if score > best_s:
                best, best_s = s, score
    return best


def _llm_answer_and_judge(q: Query, contexts: list[str], provider: str | None):
    ctx = "\n".join(f"- {c}" for c in contexts)
    ans = llm.complete(
        f"Answer using only the context. Be brief.\nContext:\n{ctx}\nQuestion: {q.text}",
        "You answer strictly from the provided context.", provider)
    if ans.provider == "mock":
        return None
    parsed, res = llm.complete_json(
        f"Question: {q.text}\nContext:\n{ctx}\nAnswer: {ans.text}\n"
        f"Gold answer: {q.answer}\n"
        'Grade as JSON only: {"faithful": 0 or 1 (answer supported by the context), '
        '"correct": 0 or 1 (matches the gold answer)}.',
        "You are a strict grader.", provider)
    if res.provider == "mock" or not isinstance(parsed, dict):
        return None
    try:
        return (float(parsed["faithful"]) >= 0.5, float(parsed["correct"]) >= 0.5,
                ans.text, ans.provider)
    except (KeyError, TypeError, ValueError):
        return None


def run_config(cfg: Config, seed: int = 0, use_llm: bool = False,
               provider: str | None = "auto", detail: bool = False) -> dict:
    t0 = time.perf_counter()
    idx = get_index(cfg, seed)
    index_ms = (time.perf_counter() - t0) * 1000
    rows, f1s = [], []
    ctx_tokens = 0
    rerank_used = "none"
    judged, faithful, correct, judge_provider = 0, 0, 0, None
    q_t0 = time.perf_counter()
    for q in queries():
        gold = set(q.gold)
        hits, rerank_used = search(idx, cfg, q.text, provider if use_llm else None)
        ranked = doc_ranking(idx, hits)
        top = hits[:cfg.k]
        contexts = [idx.chunks[i].text for i, _ in top]
        ctx_tokens += sum(est_tokens(c) for c in contexts) + est_tokens(q.text)
        answer = extractive_answer(q.text, contexts)
        f1 = token_f1(answer, q.answer)
        f1s.append(f1)
        if use_llm and judged < LLM_QUERY_CAP:
            res = _llm_answer_and_judge(q, contexts, provider)
            if res:
                faithful += res[0]
                correct += res[1]
                judged += 1
                judge_provider = res[3]
        rows.append({
            "qid": q.id, "query": q.text, "gold": list(q.gold),
            "hit": hit_at_k(ranked, gold, cfg.k),
            "rr": round(reciprocal_rank(ranked, gold), 4),
            "ndcg": round(ndcg_at_k(ranked, gold, 10), 4),
            "ctx_precision": round(context_precision(
                [idx.chunks[i].doc_id for i, _ in top], gold), 4),
            "retrieved": ranked[:5], "answer": answer, "answer_f1": round(f1, 4),
        })
    query_ms = (time.perf_counter() - q_t0) * 1000
    n = len(rows)

    def mean(key):
        return round(sum(r[key] for r in rows) / n, 4)

    ranked_all = [[*r["retrieved"]] for r in rows]
    h1 = sum(1 for r, rr in zip(rows, ranked_all, strict=True)
             if rr[:1] and rr[0] in r["gold"]) / n
    h5 = sum(1 for r, rr in zip(rows, ranked_all, strict=True)
             if set(rr[:5]) & set(r["gold"])) / n
    paid = judge_provider not in (None, "ollama", "mock") and judged > 0
    out = {
        "config": asdict(cfg), "key": cfg.key(), "seed": seed,
        "embedder_used": idx.embedder_used, "reranker_used": rerank_used,
        "n_chunks": len(idx.chunks), "n_queries": n,
        "metrics": {
            "hit_at_1": round(h1, 4), f"hit_at_{cfg.k}": mean("hit"),
            "hit_at_5": round(h5, 4), "mrr": mean("rr"), "ndcg_at_10": mean("ndcg"),
            "context_precision": mean("ctx_precision"), "answer_f1": mean("answer_f1"),
        },
        "judge": {
            "mode": "llm" if judged else "offline", "judged_queries": judged,
            "faithfulness": round(faithful / judged, 4) if judged else None,
            "correctness": round(correct / judged, 4) if judged else None,
            "provider": judge_provider,
        },
        "cost": {
            "context_tokens": ctx_tokens, "embed_tokens": idx.embed_tokens,
            "est_usd": round(ctx_tokens / 1e6 * EST_USD_PER_MTOK, 6) if paid else 0.0,
        },
        "latency": {"index_ms": round(index_ms, 2), "query_ms": round(query_ms, 2),
                    "per_query_ms": round(query_ms / n, 3)},
    }
    if detail:
        out["per_query"] = rows
    return out


def expand_grid(chunkers, sizes, overlaps, embedders, retrievals, rerankers,
                k) -> list[Config]:
    cfgs = []
    for ch, sz, ov, em, rt, rr in itertools.product(
            chunkers, sizes, overlaps, embedders, retrievals, rerankers):
        if ov >= sz:
            continue
        cfgs.append(Config(ch, sz, ov, em, rt, rr, k))
    return cfgs


def sweep(cfgs: list[Config], seed: int = 0, use_llm: bool = False,
          provider: str | None = "auto", sort_by: str = "mrr") -> list[dict]:
    if not cfgs:
        raise ValueError("empty grid")
    if len(cfgs) > MAX_SWEEP:
        raise ValueError(f"grid has {len(cfgs)} configs; cap is {MAX_SWEEP}")
    results = [run_config(c, seed, use_llm, provider) for c in cfgs]
    return leaderboard(results, sort_by)


def leaderboard(results: list[dict], sort_by: str = "mrr") -> list[dict]:
    def keyf(r):
        m = r["metrics"]
        return (-m.get(sort_by, 0.0), -m["ndcg_at_10"], -m["mrr"], r["key"])

    ranked = sorted(results, key=keyf)
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    return ranked


DEFAULT_GRID = dict(
    chunkers=("fixed", "recursive"), sizes=(16, 32), overlaps=(0,),
    embedders=("hash",), retrievals=("dense", "bm25", "hybrid"),
    rerankers=("none", "lexical"), k=3,
)
