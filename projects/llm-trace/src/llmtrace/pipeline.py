"""The instrumented app: a prompt-templated summarizer and a 2-step RAG answerer.

Every model call is a GenAI-convention span (``chat <model>``) under a request root.
Span times come from a cursor advanced by each step's latency, which is simulated for
the offline engine (deterministic) and measured for real providers.
"""

import time
from statistics import mean

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from llmtrace import corpus, llm, prompts
from llmtrace.pricing import cost_usd, list_cost_usd
from llmtrace.text import percentile, token_f1
from llmtrace.tracing import EXPORTER, TRACER

RETRIEVAL_BASE_MS, RETRIEVAL_PER_DOC_MS = 2.0, 0.5
MAX_TEXT_CHARS = 4000


def _ns(ms: float) -> int:
    return int(round(ms * 1_000_000))


class _Run:
    def __init__(self, root_name: str, attrs: dict) -> None:
        self.t = time.time_ns()
        self.start = self.t
        self.root = TRACER.start_span(root_name, start_time=self.t, attributes=attrs)
        self.ctx = trace.set_span_in_context(self.root)
        self.in_tok = self.out_tok = 0
        self.cost = self.list_cost = 0.0
        self.providers: list[str] = []

    def chat(self, step: str, spec: dict, prompt: str, provider: str, task: str,
             version: str) -> llm.LLMResult:
        res = llm.complete(prompt, spec["system"], provider,
                           max_tokens=spec["max_tokens"])
        cost = cost_usd(res.model, res.input_tokens, res.output_tokens)
        lcost = list_cost_usd(res.input_tokens, res.output_tokens)
        attrs: dict = {
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": res.provider,
            "gen_ai.system": res.provider,
            "gen_ai.request.model": res.model,
            "gen_ai.response.model": res.model,
            "gen_ai.request.max_tokens": spec["max_tokens"],
            "gen_ai.usage.input_tokens": res.input_tokens,
            "gen_ai.usage.output_tokens": res.output_tokens,
            "gen_ai.response.finish_reasons": [res.finish_reason],
            "llmtrace.step": step,
            "llmtrace.prompt.task": task,
            "llmtrace.prompt.version": version,
            "llmtrace.prompt.hash": prompts.prompt_hash(task, version)
            if step != "rewrite" else "",
            "llmtrace.latency_ms": res.latency_ms,
            "llmtrace.latency_source": res.latency_source,
            "llmtrace.cost.usd": round(cost, 8),
            "llmtrace.cost.list_usd": round(lcost, 8),
            "llmtrace.output.preview": res.text[:200],
        }
        if res.fallbacks:
            attrs["llmtrace.fallbacks"] = res.fallbacks
        span = TRACER.start_span(f"chat {res.model}", context=self.ctx,
                                 start_time=self.t, attributes=attrs)
        self.t += _ns(res.latency_ms)
        span.end(end_time=self.t)
        self.in_tok += res.input_tokens
        self.out_tok += res.output_tokens
        self.cost += cost
        self.list_cost += lcost
        self.providers.append(res.provider)
        return res

    def retrieve(self, query: str, k: int) -> list[tuple[str, float]]:
        hits = corpus.bm25(query, k)
        ms = RETRIEVAL_BASE_MS + RETRIEVAL_PER_DOC_MS * k
        span = TRACER.start_span("retrieval bm25", context=self.ctx, start_time=self.t,
                                 attributes={
            "gen_ai.operation.name": "retrieval",
            "gen_ai.data_source.id": "synthetic-corpus",
            "llmtrace.step": "retrieve",
            "llmtrace.retrieval.k": k,
            "llmtrace.retrieval.doc_ids": [h[0] for h in hits],
            "llmtrace.retrieval.scores": [h[1] for h in hits],
            "llmtrace.latency_ms": ms,
            "llmtrace.latency_source": "simulated",
        })
        self.t += _ns(ms)
        span.end(end_time=self.t)
        return hits

    def finish(self, extra: dict) -> str:
        self.root.set_attributes({
            "llmtrace.tokens.input": self.in_tok,
            "llmtrace.tokens.output": self.out_tok,
            "llmtrace.cost.usd": round(self.cost, 8),
            "llmtrace.cost.list_usd": round(self.list_cost, 8),
            "llmtrace.latency_ms": round((self.t - self.start) / 1e6, 3),
            "llmtrace.provider": self.providers[-1] if self.providers else "offline",
            **extra,
        })
        self.root.set_status(Status(StatusCode.OK))
        self.root.end(end_time=self.t)
        return format(self.root.get_span_context().trace_id, "032x")


def run_summarize(version: str, provider: str, doc_id: str | None = None,
                  text: str | None = None, eval_run: bool = False) -> dict:
    spec = prompts.TEMPLATES["summarize"][version]
    gold = None
    if doc_id is not None:
        d = corpus.docs()[doc_id]
        text, gold = d["text"], d["summary"]
    assert text is not None
    run = _Run("llmtrace.request", {
        "llmtrace.task": "summarize", "llmtrace.prompt.version": version,
        "llmtrace.eval": eval_run, "llmtrace.input.doc_id": doc_id or "",
        "llmtrace.input.chars": len(text)})
    res = run.chat("summarize", spec, spec["template"].format(document=text), provider,
                   "summarize", version)
    f1 = round(token_f1(res.text, gold), 4) if gold else None
    tid = run.finish({"llmtrace.quality.f1": f1} if f1 is not None else {})
    return {"trace_id": tid, "answer": res.text, "f1": f1, "gold": gold}


def run_rag(version: str, provider: str, question: str, qid: str | None = None,
            eval_run: bool = False) -> dict:
    spec = prompts.TEMPLATES["rag"][version]
    gold = None
    if qid is not None:
        gold = next(q["gold"] for q in corpus.questions() if q["id"] == qid)
    run = _Run("llmtrace.request", {
        "llmtrace.task": "rag", "llmtrace.prompt.version": version,
        "llmtrace.eval": eval_run, "llmtrace.input.question_id": qid or "",
        "llmtrace.input.chars": len(question)})
    rw = prompts.REWRITE
    kw = run.chat("rewrite", rw, rw["template"].format(question=question), provider,
                  "rag", version)
    hits = run.retrieve(kw.text or question, spec["top_k"])
    docs = corpus.docs()
    context = "\n".join(docs[h[0]]["text"] for h in hits)
    res = run.chat("answer", spec, spec["template"].format(
        context=context, question=question), provider, "rag", version)
    f1 = round(token_f1(res.text, gold), 4) if gold else None
    tid = run.finish({"llmtrace.quality.f1": f1} if f1 is not None else {})
    return {"trace_id": tid, "answer": res.text, "f1": f1, "gold": gold,
            "retrieved": [h[0] for h in hits]}


def _root(spans):
    return next(s for s in spans if s.parent is None)


def trace_summary(spans) -> dict:
    r = _root(spans)
    a = r.attributes
    return {
        "trace_id": format(r.context.trace_id, "032x"),
        "start_unix_nano": str(r.start_time),
        "task": a.get("llmtrace.task"),
        "prompt_version": a.get("llmtrace.prompt.version"),
        "provider": a.get("llmtrace.provider"),
        "eval": bool(a.get("llmtrace.eval")),
        "n_spans": len(spans),
        "latency_ms": a.get("llmtrace.latency_ms"),
        "input_tokens": a.get("llmtrace.tokens.input"),
        "output_tokens": a.get("llmtrace.tokens.output"),
        "cost_usd": a.get("llmtrace.cost.usd"),
        "list_cost_usd": a.get("llmtrace.cost.list_usd"),
        "f1": a.get("llmtrace.quality.f1"),
    }


def _plain(v):
    return list(v) if isinstance(v, (tuple, list)) else v


def trace_detail(spans) -> dict:
    root = _root(spans)
    t0 = root.start_time
    out = []
    for s in sorted(spans, key=lambda s: (s.start_time, s.parent is not None)):
        a = {k: _plain(v) for k, v in dict(s.attributes or {}).items()}
        out.append({
            "span_id": format(s.context.span_id, "016x"),
            "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
            "name": s.name,
            "offset_ms": round((s.start_time - t0) / 1e6, 3),
            "duration_ms": round((s.end_time - s.start_time) / 1e6, 3),
            "input_tokens": a.get("gen_ai.usage.input_tokens"),
            "output_tokens": a.get("gen_ai.usage.output_tokens"),
            "cost_usd": a.get("llmtrace.cost.usd"),
            "list_cost_usd": a.get("llmtrace.cost.list_usd"),
            "attributes": a,
        })
    return {**trace_summary(spans), "spans": out}


def list_traces(include_eval: bool = True) -> list[dict]:
    rows = [trace_summary(sp) for _, sp in EXPORTER.traces()]
    rows = [r for r in rows if include_eval or not r["eval"]]
    return list(reversed(rows))


def stats(include_eval: bool = True) -> dict:
    rows = list_traces(include_eval)
    lat = [r["latency_ms"] for r in rows]
    cost = [r["list_cost_usd"] for r in rows]
    return {
        "n_traces": len(rows),
        "latency_ms": {"p50": round(percentile(lat, 50), 3),
                       "p95": round(percentile(lat, 95), 3)},
        "list_cost_usd_per_request": round(mean(cost), 8) if cost else 0.0,
        "list_cost_usd_total": round(sum(cost), 8),
        "cost_usd_total": round(sum(r["cost_usd"] for r in rows), 8),
        "input_tokens_total": sum(r["input_tokens"] for r in rows),
        "output_tokens_total": sum(r["output_tokens"] for r in rows),
    }


def compare(task: str, provider: str) -> dict:
    out = []
    for v in prompts.VERSIONS:
        rows = []
        if task == "summarize":
            for did in corpus.docs():
                r = run_summarize(v, provider, doc_id=did, eval_run=True)
                rows.append(r)
        else:
            for q in corpus.questions():
                rows.append(run_rag(v, provider, q["question"], q["id"], eval_run=True))
        sums = [trace_summary(EXPORTER.get(int(r["trace_id"], 16))) for r in rows]
        lat = [s["latency_ms"] for s in sums]
        out.append({
            "version": v, "n": len(rows),
            "latency_ms": {"p50": round(percentile(lat, 50), 3),
                           "p95": round(percentile(lat, 95), 3)},
            "mean_input_tokens": round(mean(s["input_tokens"] for s in sums), 2),
            "mean_output_tokens": round(mean(s["output_tokens"] for s in sums), 2),
            "list_cost_usd_per_request": round(mean(s["list_cost_usd"] for s in sums), 8),
            "list_cost_usd_total": round(sum(s["list_cost_usd"] for s in sums), 8),
            "f1": round(mean(r["f1"] for r in rows), 4),
        })
    a, b = out
    return {"task": task, "provider": provider, "versions": out,
            "delta_v2_vs_v1": {
                "latency_p50_ms": round(
                    b["latency_ms"]["p50"] - a["latency_ms"]["p50"], 3),
                "list_cost_usd_per_request": round(
                    b["list_cost_usd_per_request"] - a["list_cost_usd_per_request"], 8),
                "f1": round(b["f1"] - a["f1"], 4)}}
