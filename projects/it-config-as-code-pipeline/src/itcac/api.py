import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from itcac import __version__, estate, evaluate, gateway, narrate, pipeline, review

STATIC = Path(__file__).parent / "static"
STATE = pipeline.Pipeline()
JOBS: dict[str, dict] = {}

app = FastAPI(title="it-config-as-code-pipeline", version=__version__)


class PR(BaseModel):
    title: str = Field(max_length=120)
    author: str = Field(max_length=40)
    changes: dict[str, bool | int | str] = Field(max_length=10)
    rollback: str = Field(default="", max_length=300)


class Merge(BaseModel):
    pr: PR
    approvers: list[str] = Field(max_length=5)


class Revert(BaseModel):
    setting: str = Field(max_length=60)
    who: str = Field(max_length=40)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/state")
def state() -> dict:
    return {"pull_requests": review.PULL_REQUESTS, "owners": estate.OWNERS, "platforms": estate.PLATFORMS,
            "settings": {k: v | {"git": STATE.git[k]} for k, v in estate.SETTINGS.items()}, "gateway": bool(gateway.URL)}


@app.post("/api/check")
def check(pr: PR) -> dict:
    return review.run(pr.model_dump(), STATE.git)


@app.post("/api/merge")
def merge(body: Merge) -> dict:
    try:
        return STATE.merge(body.pr.model_dump(), body.approvers)
    except pipeline.Refused as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/drift")
def drift() -> dict:
    return {"findings": STATE.drift(), "checked": len(STATE.git)}


@app.post("/api/drift/revert")
def revert(body: Revert) -> dict:
    try:
        STATE.revert(body.setting, body.who)
    except pipeline.Refused as e:
        raise HTTPException(409, str(e)) from e
    return {"findings": STATE.drift()}


@app.get("/api/drift/adopt/{setting}")
def adopt(setting: str) -> dict:
    try:
        return STATE.adopt_pr(setting)
    except pipeline.Refused as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/expiry")
def expiry() -> dict:
    return {"certificates": pipeline.expiry(), "as_of": estate.AS_OF.isoformat()}


@app.get("/api/log")
def log() -> dict:
    return {"entries": STATE.log, "intact": STATE.log_intact()}


@app.post("/api/reset")
def reset() -> dict:
    with STATE.lock:
        STATE.reset()
    return {"ok": True}


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.evaluate()


def _explain(job: str, facts: dict, visitor: str) -> None:
    try:
        g = gateway.chat(narrate.SYSTEM, f"Facts:\n{facts['text']}", visitor, max_tokens=110)
    except Exception as e:  # any gateway fault must end the job, or the page waits forever
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "No language model was available; the facts below are the code-written notice."}
        return
    ok, why = narrate.verify(g["text"], facts)
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why}


@app.post("/api/explain")
def explain(pr: PR, request: Request) -> dict:
    result = review.run(pr.model_dump(), STATE.git)
    if not result["plan"]:
        raise HTTPException(422, "fix the schema errors first")
    facts = narrate.facts(pr.model_dump(), result)
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    threading.Thread(target=_explain, args=(job, facts, visitor), daemon=True).start()
    return {"job": job, "facts": facts["text"]}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
