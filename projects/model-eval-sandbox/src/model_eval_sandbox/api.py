"""FastAPI service: run models in the sandbox, read the audit record, run the red-team suite."""
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from model_eval_sandbox import __version__, heldout, narrate, redteam
from model_eval_sandbox.sandbox import NETNS, SLOTS
from model_eval_sandbox.service import Service

STATIC = Path(__file__).parent / "static"
svc = Service()
app = FastAPI(title="model-eval-sandbox", version=__version__,
              description="Isolated, audited evaluation of a customer model.")
MAX_BODY = 256 * 1024


class BodyLimit:
    """Counts the bytes that arrive, because a chunked request states no length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            part = await receive()
            if part["type"] != "http.request":
                return
            body += part.get("body", b"")
            more = part.get("more_body", False)
            if len(body) > MAX_BODY:
                refusal = JSONResponse({"detail": "request over 256 KB"}, status_code=413)
                return await refusal(scope, receive, send)
        waiting = [{"type": "http.request", "body": body, "more_body": False}]

        async def replay():
            return waiting.pop() if waiting else await receive()

        await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


class RunReq(BaseModel):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    kind: str = Field(pattern="^(weights|api)$")
    source: str = Field(min_length=10, max_length=20000)


@contextmanager
def slot():
    if not SLOTS.acquire(blocking=False):
        raise HTTPException(503, "busy: other models are running, try again in a moment")
    try:
        yield
    finally:
        SLOTS.release()


def visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (req.client.host if req.client else ""))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "netns": NETNS, "audit_events": svc.audit.head()["length"]}


@app.get("/api/models")
def models() -> list[dict]:
    return svc.public_models()


@app.get("/api/heldout")
def heldout_preview() -> dict:
    return {"n": len(svc.items), "labels": heldout.LABELS, "modalities": heldout.MODALITIES,
            "preview": svc.items[:3], "note": "synthetic text; labels never enter the sandbox"}


@app.post("/api/run")
def run(body: RunReq, req: Request) -> dict:
    with slot():
        return svc.run(body.name, body.kind, body.source, visitor=visitor(req))


@app.post("/api/run/{name}")
def run_sample(name: str, req: Request) -> dict:
    m = svc.models.get(name)
    if not m:
        raise HTTPException(404, "unknown model")
    with slot():
        return svc.run(m["name"], m["kind"], m["source"], visitor=visitor(req))


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    run = svc.audit.get_run(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    events = svc.audit.rows(run_id)
    return {"run": run, "events": events}


@app.post("/api/runs/{run_id}/narrate")
def narrate_run(run_id: str, req: Request) -> dict:
    run = svc.audit.get_run(run_id)
    if not run:
        raise HTTPException(404, "unknown run")
    events = svc.audit.rows(run_id)
    end = next((e["detail"] for e in events if e["kind"] == "run.end"), None)
    if not end:
        raise HTTPException(404, "the record of this run is no longer kept")
    rec = {"model": run["model"], "status": run["status"], "events": events, "accuracy": end["accuracy"],
           "wall_ms": end["wall_ms"]}
    return narrate.narrate(rec, visitor(req))


@app.post("/api/redteam")
def red_team(req: Request) -> dict:
    with slot():
        return redteam.run_suite(svc, visitor(req))


@app.post("/api/onboard")
def onboard(body: RunReq, req: Request) -> dict:
    with slot():
        return svc.onboard(body.name, body.kind, body.source, visitor(req))


@app.get("/api/eval")
def eval_table() -> dict:
    return svc.leaderboard()


@app.get("/api/audit/verify")
def verify(tamper: int | None = None) -> dict:
    return svc.audit.tamper_demo(tamper) if tamper else svc.audit.verify()


@app.get("/api/audit/head")
def head() -> dict:
    return svc.audit.head()


@app.post("/api/audit/try-edit/{seq}")
def try_edit(seq: int) -> dict:
    return {"seq": seq, "result": svc.audit.try_edit(seq)}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
