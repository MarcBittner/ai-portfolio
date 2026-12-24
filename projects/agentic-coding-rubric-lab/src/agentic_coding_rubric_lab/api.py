from __future__ import annotations

import json
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from . import agents, corpus, env, grading, live, llm, sandbox
from .rubric import CRITERIA, Rubric, default_rubric
from .schema import ExportRecord, to_export
from .tasks import BY_ID, FAMILIES, TASKS

STATIC = Path(__file__).parent / "static"
registry = env.Registry()
live_runs: dict[str, dict] = {}
_live_lock = threading.Lock()
LIVE_CAP = 100


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=corpus.build, daemon=True).start()
    yield


app = FastAPI(title="agentic-coding-rubric-lab", version="0.1.0", lifespan=lifespan)


@app.exception_handler(sandbox.Busy)
def busy(_: Request, e: sandbox.Busy):
    return JSONResponse({"detail": str(e)}, status_code=503)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


@app.get("/health")
def health():
    return {"status": "ok", "corpus_ready": corpus._ready.is_set()}


@app.get("/api/info")
def info():
    return {"gateway": llm.configured(), "tasks": len(TASKS), "agents": list(agents.AGENTS) + list(agents.LLM_AGENTS),
            "criteria": CRITERIA, "families": FAMILIES}


@app.get("/api/tasks")
def tasks():
    return [corpus.task_view(t.id) for t in TASKS]


@app.get("/api/agents")
def agent_list():
    return ([{"id": a, "kind": k, "about": d} for a, (k, d) in agents.AGENTS.items()]
            + [{"id": a, "kind": k, "about": d} for a, (k, d) in agents.LLM_AGENTS.items()])


class RunReq(BaseModel):
    task_id: str
    agent: str


def _store(rec: dict) -> dict:
    with _live_lock:
        live_runs[rec["id"]] = rec
        while len(live_runs) > LIVE_CAP:
            live_runs.pop(next(iter(live_runs)))
    return rec


def _public(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if k != "visible_output"}


@app.post("/api/run")
def run(req: RunReq, request: Request):
    if req.task_id not in BY_ID:
        raise HTTPException(404, "unknown task")
    task = BY_ID[req.task_id]
    if req.agent in agents.AGENTS:
        return _public(corpus.ready()[f"{task.id}:{req.agent}"])
    if req.agent in agents.LLM_AGENTS:
        return _public(_store(live.run_llm_agent(task, req.agent, visitor(request))))
    raise HTTPException(404, "unknown agent")


@app.get("/api/attempt/{attempt_id:path}")
def attempt(attempt_id: str):
    rec = live_runs.get(attempt_id) or corpus.ready().get(attempt_id)
    if not rec:
        raise HTTPException(404, "unknown attempt")
    return _public(rec)


@app.get("/api/rubric")
def rubric_default():
    return default_rubric().model_dump()


@app.post("/api/grade")
def grade(rubric: Rubric):
    corpus.ready()
    rows = corpus.rescored(rubric)
    return {"rows": rows, "benchmark": corpus.benchmark(rubric)["rows"]}


@app.get("/api/benchmark")
def benchmark():
    corpus.ready()
    return corpus.benchmark()


@app.get("/api/export/{attempt_id:path}")
def export_one(attempt_id: str):
    rec = live_runs.get(attempt_id) or corpus.ready().get(attempt_id)
    if not rec:
        raise HTTPException(404, "unknown attempt")
    return to_export(rec, grading.SEED)


@app.get("/api/export.jsonl")
def export_all():
    lines = [json.dumps(to_export(r, grading.SEED), sort_keys=True) for r in corpus.ready().values() if r["verdict"] != "clean"]
    return PlainTextResponse("\n".join(lines) + "\n", media_type="application/x-ndjson")


@app.get("/api/schema")
def schema():
    return ExportRecord.model_json_schema()


class ExplainReq(BaseModel):
    attempt_id: str


@app.post("/api/explain")
def explain(req: ExplainReq, request: Request):
    rec = live_runs.get(req.attempt_id) or corpus.ready().get(req.attempt_id)
    if not rec:
        raise HTTPException(404, "unknown attempt")
    return live.explain(rec, visitor(request))


class ResetReq(BaseModel):
    task_id: str
    seed: int = grading.SEED


class StepReq(BaseModel):
    episode_id: str
    action: dict


@app.post("/api/env/reset")
def env_reset(req: ResetReq):
    try:
        ep = registry.reset(req.task_id, req.seed)
    except env.EnvError as e:
        raise HTTPException(400, str(e)) from e
    return {"episode_id": ep.id, "observation": ep.observation(), "files": ep.files}


@app.post("/api/env/step")
def env_step(req: StepReq):
    try:
        ep = registry.get(req.episode_id)
        obs, reward, done, info = ep.step(req.action)
    except env.EnvError as e:
        raise HTTPException(400, str(e)) from e
    return {"observation": obs, "reward": reward, "done": done, "info": info}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
