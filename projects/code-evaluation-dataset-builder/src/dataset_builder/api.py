"""FastAPI service: task bank, grading, benchmark, JSONL export and the single-page UI."""

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from dataset_builder import __version__, dataset, engine, llm_client
from dataset_builder.tasks import BY_ID, FAMILIES, PROFILE_NOTE, PROFILES, TASKS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 64 * 1024


class BodyLimit:
    """Reads the body before the app does and answers 413 as soon as more than MAX_BODY bytes have arrived."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                answer = JSONResponse({"detail": f"request larger than {MAX_BODY // 1024} KB"}, 413,
                                      {"connection": "close"})
                return await answer(scope, receive, send)
        first = [{"type": "http.request", "body": body, "more_body": False}]

        async def replay():
            return first.pop() if first else await receive()

        return await self.app(scope, replay, send)


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=engine.benchmark, daemon=True).start()
    yield


app = FastAPI(title="code-evaluation-dataset-builder", version=__version__, lifespan=lifespan)
app.add_middleware(BodyLimit)


@app.exception_handler(engine.Busy)
def busy(_: Request, __: engine.Busy) -> JSONResponse:
    return JSONResponse({"detail": "busy: the grader is working for other visitors, try again in a moment"}, 503,
                        {"retry-after": "3"})


class AttemptReq(BaseModel):
    task_id: str
    profile: str | None = None
    llm: bool = False
    seed: int = Field(engine.DEFAULT_SEED, ge=0, le=999)


class CaseIn(BaseModel):
    args: list
    expected: object


class AuthorReq(BaseModel):
    fn: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,40}$")
    reference: str = Field(max_length=6000)
    cases: list[CaseIn] = Field(min_length=1, max_length=30)
    attempt: str | None = Field(None, max_length=6000)


def _task(task_id: str):
    if task_id not in BY_ID:
        raise HTTPException(404, "unknown task")
    return BY_ID[task_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tasks": len(TASKS), "llm_gateway": bool(llm_client.GATEWAY)}


@app.get("/api/tasks")
def tasks() -> dict:
    return {"families": FAMILIES, "profiles": {p: PROFILE_NOTE[p] for p in PROFILES},
            "tasks": [{**t.public(), "reference": t.reference} for t in TASKS]}


@app.post("/api/attempt")
def attempt(req: AttemptReq) -> dict:
    task = _task(req.task_id)
    if req.llm:
        return engine.llm_attempt(task.id, req.seed)
    if req.profile not in PROFILES:
        raise HTTPException(422, f"profile must be one of {PROFILES}")
    return {"available": True, "tier_label": f"scripted: {PROFILE_NOTE[req.profile]}",
            "record": engine.scripted(task.id, req.profile, req.seed)}


@app.get("/api/benchmark")
def benchmark(seed: int = engine.DEFAULT_SEED) -> dict:
    if not 0 <= seed <= 999:
        raise HTTPException(422, "seed must be 0..999")
    b = engine.benchmark(seed)
    return {k: b[k] for k in ("seed", "digest", "rows", "quality", "profiles")}


@app.get("/api/schema")
def schema() -> dict:
    return dataset.RECORD_SCHEMA


@app.get("/api/export.jsonl", response_class=PlainTextResponse)
def export(scope: str = "failures", seed: int = engine.DEFAULT_SEED) -> PlainTextResponse:
    if scope not in ("failures", "all") or not 0 <= seed <= 999:
        raise HTTPException(422, "scope is failures|all, seed 0..999")
    text = engine.failures_jsonl(seed) if scope == "failures" else engine.all_jsonl(seed)
    return PlainTextResponse(text, media_type="application/x-ndjson",
                             headers={"content-disposition": f'attachment; filename="{scope}-{seed}.jsonl"'})


@app.post("/api/validate")
def validate(record: dict) -> dict:
    errors = dataset.validate(record)
    return {"valid": not errors, "errors": errors}


@app.post("/api/author/check")
def author_check(req: AuthorReq) -> dict:
    return engine.author_check(req.fn, req.reference, [c.model_dump() for c in req.cases])


@app.post("/api/author/grade")
def author_grade(req: AuthorReq) -> dict:
    if not req.attempt:
        raise HTTPException(422, "attempt is required")
    return {"record": engine.author_grade(req.fn, req.reference, [c.model_dump() for c in req.cases], req.attempt)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
