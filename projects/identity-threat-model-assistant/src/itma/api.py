import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from itma import __version__, evaluation, gateway, model

STATIC = Path(__file__).parent / "static"
MODELS: dict[str, dict] = {}
JOBS: dict[str, dict] = {}
KEEP = 200

app = FastAPI(title="identity-threat-model-assistant", version=__version__)


class DesignIn(BaseModel):
    feature: str = Field(default="Untitled feature", max_length=120)
    text: str = Field(min_length=20, max_length=4000)


class UpdateIn(BaseModel):
    status: str
    note: str = Field(default="", max_length=300)


def _keep(store: dict, key: str, value: dict) -> None:
    store[key] = value
    while len(store) > KEEP:
        store.pop(next(iter(store)), None)


def _get(mid: str) -> dict:
    if mid not in MODELS:
        raise HTTPException(404, "unknown threat model; run it again")
    return MODELS[mid]


def _view(mid: str) -> dict:
    m = MODELS[mid]
    return {"id": mid, "feature": m["feature"], "items": m["items"], "gate": model.gate(m["items"])}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "threats": len(model.THREATS)}


@app.get("/api/samples")
def samples() -> list[dict]:
    return [{k: d[k] for k in ("id", "title", "text")} for d in evaluation.DESIGNS]


@app.get("/api/library")
def library() -> list[dict]:
    return [{k: t[k] for k in ("id", "title", "stride", "severity", "mitigation", "pipeline_check")} for t in model.THREATS]


@app.post("/api/models")
def create(body: DesignIn) -> dict:
    mid = uuid.uuid4().hex[:12]
    _keep(MODELS, mid, {"feature": body.feature, "text": body.text, "items": model.threat_model(body.text)})
    return _view(mid)


@app.post("/api/models/{mid}/threats/{tid}")
def set_status(mid: str, tid: str, body: UpdateIn) -> dict:
    item = next((i for i in _get(mid)["items"] if i["id"] == tid), None)
    if item is None:
        raise HTTPException(404, "that threat is not in this model")
    try:
        model.update(item, body.status, body.note)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return _view(mid)


@app.get("/api/models/{mid}/tickets")
def tickets(mid: str) -> list[str]:
    m = _get(mid)
    return [model.ticket(i, m["feature"]) for i in m["items"] if i["status"] in ("open", "planned")]


def _draft(job: str, m: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*model.draft_prompt(m["text"], m["items"]), visitor=visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway had no language model available. The code-built threat model stands."}
        return
    ok, why, draft = model.check_draft(g["text"], m["text"], m["items"])
    JOBS[job] = out | {"used": ok, "check": why, "raw": g["text"]} | draft


@app.post("/api/models/{mid}/draft")
def draft(mid: str, request: Request) -> dict:
    m = _get(mid)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    job = uuid.uuid4().hex[:12]
    _keep(JOBS, job, {"state": "pending"})
    threading.Thread(target=_draft, args=(job, m, visitor), daemon=True).start()
    return {"job": job}


@app.get("/api/jobs/{job}")
def job_state(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluation.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
