import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from langgraph.types import Command
from pydantic import BaseModel

from iei import __version__, data, evaluate, graphstore, llm, pipeline, retrieval

STATIC = Path(__file__).parent / "static"
MAX_RUNS = 60
RUNS: dict[str, dict] = {}
_lock = threading.Lock()
graph = pipeline.build()
_eval: dict = {}

app = FastAPI(title="incident-evidence-investigator", version=__version__)


class RunRequest(BaseModel):
    incident: str
    mode: str = "hybrid+graph"
    use_model: bool = True


class Review(BaseModel):
    decisions: dict[str, str]


def _config(run: str) -> dict:
    return {"configurable": {"thread_id": run}}


def _view(run: str) -> dict:
    s = graph.get_state(_config(run)).values
    hits = [{**h, **{k: retrieval.BY_ID[h["id"]][k] for k in ("kind", "title", "text")}} for h in s.get("hits", [])]
    keys = ("timeline", "threads", "model_note", "report", "trace")
    return {"run": run, "state": RUNS[run]["state"], "error": RUNS[run]["error"], "evidence": hits} | {k: s.get(k) for k in keys}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "incidents": len(data.INCIDENTS), "graph_controls": len(graphstore.required_controls("INC-214"))}


@app.get("/api/incidents")
def incidents() -> dict:
    return {"model": bool(llm.URL), "modes": retrieval.MODES, "cypher": [graphstore.REQUIRED, graphstore.LINKED],
            "incidents": [{k: i[k] for k in ("id", "title", "site", "date", "report")} for i in data.INCIDENTS]}


@app.post("/api/runs")
def start(body: RunRequest, request: Request) -> dict:
    if body.incident not in pipeline.INCIDENTS or body.mode not in retrieval.MODES:
        raise HTTPException(422, "unknown incident or retrieval mode")
    run = uuid.uuid4().hex[:12]
    with _lock:
        while len(RUNS) >= MAX_RUNS:
            old = next(iter(RUNS))
            RUNS.pop(old)
            graph.checkpointer.delete_thread(old)
        RUNS[run] = {"state": "running", "error": ""}
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    start_state = body.model_dump() | {"visitor": visitor}

    def work():
        try:
            graph.invoke(start_state, _config(run))
            RUNS.get(run, {})["state"] = "awaiting review"
        except Exception as e:
            RUNS.get(run, {}).update(state="failed", error=type(e).__name__)

    threading.Thread(target=work, daemon=True).start()
    return {"run": run}


@app.get("/api/runs/{run}")
def get_run(run: str) -> dict:
    if run not in RUNS:
        raise HTTPException(404, "unknown run")
    return _view(run)


@app.post("/api/runs/{run}/review")
def review(run: str, body: Review) -> dict:
    with _lock:
        if run not in RUNS:
            raise HTTPException(404, "unknown run")
        if RUNS[run]["state"] != "awaiting review":
            raise HTTPException(409, f"run is {RUNS[run]['state']}")
        threads = {t["id"] for t in graph.get_state(_config(run)).values["threads"]}
        if set(body.decisions) != threads or set(body.decisions.values()) - {"accept", "reject"}:
            raise HTTPException(422, "accept or reject every causal thread")
        graph.invoke(Command(resume=body.decisions), _config(run))
        RUNS[run]["state"] = "reviewed"
    return _view(run)


@app.get("/api/evaluation")
def evaluation() -> dict:
    with _lock:
        if not _eval:
            _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
