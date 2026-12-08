from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from llmtrace import __version__, corpus, llm, pipeline, prompts
from llmtrace.models import CompareRequest, RunRequest
from llmtrace.pricing import PRICES, REFERENCE_MODEL
from llmtrace.tracing import EXPORTER, otlp_json

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="llm-trace", version=__version__,
              description="OpenTelemetry GenAI tracing, token and cost accounting.")


def _tid(trace_id: str) -> int:
    if len(trace_id) != 32:
        raise HTTPException(status_code=422, detail="trace id is 32 hex characters")
    try:
        return int(trace_id, 16)
    except ValueError:
        raise HTTPException(status_code=422,
                            detail="trace id is 32 hex characters") from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "docs": len(corpus.docs()),
            "questions": len(corpus.questions()), "traces": len(EXPORTER.traces()),
            "ollama": llm.reachable()}


@app.get("/providers")
def providers() -> dict:
    out = llm.providers_status()
    out["pricing_usd_per_mtok"] = {m: {"input": p[0], "output": p[1]}
                                   for m, p in PRICES.items()}
    out["list_price_reference"] = REFERENCE_MODEL
    return out


@app.get("/prompts")
def get_prompts() -> dict:
    return {"prompts": prompts.catalog(),
            "docs": [{"id": d["id"], "title": d["title"]} for d in corpus.load()["docs"]],
            "questions": [{"id": q["id"], "question": q["question"]}
                          for q in corpus.questions()]}


@app.post("/run")
def run(req: RunRequest) -> dict:
    if req.task == "summarize":
        out = pipeline.run_summarize(req.prompt_version, req.provider, req.doc_id,
                                     req.text)
    else:
        qid = req.question_id
        question = req.question or next(
            q["question"] for q in corpus.questions() if q["id"] == qid)
        out = pipeline.run_rag(req.prompt_version, req.provider, question, qid)
    return {**out, "trace": pipeline.trace_summary(
        EXPORTER.get(int(out["trace_id"], 16)))}


@app.get("/traces")
def traces(include_eval: bool = True) -> dict:
    return {"traces": pipeline.list_traces(include_eval),
            "stats": pipeline.stats(include_eval)}


@app.get("/traces/export")
def export(trace_id: str | None = None) -> JSONResponse:
    if trace_id:
        spans = EXPORTER.get(_tid(trace_id))
        if spans is None:
            raise HTTPException(status_code=404, detail="trace not found")
        groups = [spans]
    else:
        groups = [sp for _, sp in EXPORTER.traces()]
    return JSONResponse(otlp_json(groups), headers={
        "content-disposition": 'attachment; filename="llm-trace-otlp.json"'})


@app.get("/traces/{trace_id}")
def trace_detail(trace_id: str) -> dict:
    spans = EXPORTER.get(_tid(trace_id))
    if spans is None:
        raise HTTPException(status_code=404, detail="trace not found")
    return pipeline.trace_detail(spans)


@app.post("/compare")
def compare(req: CompareRequest) -> dict:
    return pipeline.compare(req.task, req.provider)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
