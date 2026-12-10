import re
from functools import lru_cache

from . import budget, llm
from .chunk import Chunk, build
from .search import SEC_REF, Index, coverage, ids_in, norm_ids, retrieve

MIN_COVERAGE = 0.6
MAX_OUT = 160
SYSTEM = (
    "You answer flight crew questions using only the numbered sources. Reply in at most 3 short sentences. "
    "Cite every claim as [S1], [S2]. If the sources do not contain the answer, reply exactly: NOT IN SOURCES."
)


@lru_cache(maxsize=4)
def index_for(mode: str) -> Index:
    return Index(build(mode))


def _tools(index: Index, query: str) -> tuple[list[Chunk], list[str]]:
    """Structured lookups, available only where ingestion kept table rows as records."""
    ids = ids_in(norm_ids(query))
    trace, found = [], []
    for c in index.chunks:
        if c.kind != "table" or c.key.lower() not in ids:
            continue
        if c.title == "Crew alert messages":
            found.append(c)
            trace.append(f"tool crew_alert({c.key}) -> {c.id}")
            m = SEC_REF.search(c.text)
            if m:
                linked = next((x for x in index.chunks if x.doc == c.doc and x.sec == m.group(1)), None)
                if linked:
                    found.append(linked)
                    trace.append(f"follow reference section {m.group(1)} -> {linked.id}")
        elif c.title == "Dispatch with inoperative equipment":
            found.append(c)
            trace.append(f"tool equipment_list({c.key}) -> {c.id}")
    return found, trace


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def _validate(text: str, sources: list[Chunk]) -> str | None:
    cites = {int(n) for n in re.findall(r"\[S(\d+)\]", text)}
    if not cites:
        return "no citation"
    if any(not 1 <= n <= len(sources) for n in cites):
        return "cites a source that was not retrieved"
    allowed = set().union(*(_numbers(s.text) for s in sources))
    stray = _numbers(re.sub(r"\[S\d+\]", "", text)) - allowed
    if stray:
        return f"states numbers not in the sources: {sorted(stray)}"
    return None


def ask(question: str, mode: str = "layout", strategy: str = "hybrid_rerank", use_model: bool = False, visitor: str = "") -> dict:
    index = index_for(mode)
    trace = [f"ingest: {mode} chunker, {len(index.chunks)} chunks"]
    tool_chunks, tool_trace = _tools(index, question) if mode == "layout" else ([], [])
    trace += tool_trace
    hits = retrieve(index, question, strategy)
    trace.append(f"search: {strategy}, top {len(hits)}")
    cov = coverage(index, question, hits)
    if not tool_chunks and cov <= MIN_COVERAGE:
        trace.append(f"refuse: question words found in retrieved text {cov:.0%}, at or below {MIN_COVERAGE:.0%}")
        return {"refused": True, "answer": "The loaded documents do not say. Nothing retrieved covers this question; closest passages are listed for a person to check.",
                "source": "code (refusal rule)", "citations": [], "warnings": [], "trace": trace, "coverage": round(cov, 2), "hits": _hits(hits)}
    evidence = tool_chunks or [h["chunk"] for h in hits[:1]]
    sources = list(evidence)
    for h in hits:
        if len(sources) >= 3:
            break
        if h["chunk"].id not in {s.id for s in sources}:
            sources.append(h["chunk"])
    answer, source = "\n".join(c.text for c in evidence), "extractive (the passage as written)"
    if use_model:
        prompt = "\n\n".join(f"[S{i + 1}] ({c.cite})\n{c.text}" for i, c in enumerate(sources)) + f"\n\nQuestion: {question}"
        tokens_in = budget.estimate(SYSTEM + prompt)
        if not budget.BUDGET.reserve(tokens_in, MAX_OUT):
            trace.append("budget: daily token limit reached, model not called")
            source = "extractive; the token budget is spent, so the model was not called"
            return _result(answer, source, evidence, sources, cov, trace, hits)
        try:
            r = llm.chat(SYSTEM, prompt, MAX_OUT, visitor)
            budget.BUDGET.settle(MAX_OUT, budget.estimate(r.text))
            trace.append(f"budget: about {tokens_in + budget.estimate(r.text)} tokens, {budget.BUDGET.used} of {budget.BUDGET.limit} used today")
            problem = None if "NOT IN SOURCES" not in r.text else "model said not in sources"
            problem = problem or _validate(r.text, sources)
            if problem:
                trace.append(f"model answer rejected by code: {problem}")
                source = f"extractive; the model answer ({r.source}) was rejected: {problem}"
            else:
                answer, source = r.text.strip(), f"model: {r.source}; citations and numbers checked by code"
        except llm.Unavailable as e:
            budget.BUDGET.cancel(tokens_in, MAX_OUT)
            trace.append(f"model unavailable: {e}")
            source = f"extractive; model unavailable ({e})"
    return _result(answer, source, evidence, sources, cov, trace, hits)


def _result(answer: str, source: str, evidence: list[Chunk], sources: list[Chunk], cov: float, trace: list[str], hits: list[dict]) -> dict:
    warnings = [w for c in evidence for w in c.warnings]
    return {"refused": False, "answer": answer, "source": source, "warnings": warnings, "coverage": round(cov, 2), "trace": trace,
            "citations": [{"n": i + 1, "id": c.id, "cite": c.cite, "used": c in evidence} for i, c in enumerate(sources)], "hits": _hits(hits)}


def _hits(hits: list[dict]) -> list[dict]:
    return [{"id": h["chunk"].id, "cite": h["chunk"].cite, "text": h["chunk"].text, "score": h["score"], "bm25": h["bm25"], "cosine": h["cosine"]} for h in hits]
