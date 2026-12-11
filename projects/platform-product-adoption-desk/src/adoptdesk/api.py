from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from adoptdesk import gateway, intake, metrics, note, plan, read
from adoptdesk.evaluate import evaluate
from adoptdesk.fleet import CHANGES, CLUSTERS, REPLIES

app = FastAPI(title="Platform product adoption desk")
STATIC = Path(__file__).parent / "static"

ChangeId = Literal["workload-identity", "k8s-upgrade", "default-deny"]
Tag = Literal["ready", "freeze", "needs-help", "objection", "unclear"]


class RunAsk(BaseModel):
    change: ChangeId
    tags: dict[str, Tag] = Field(default_factory=dict, max_length=12)
    upto: int = Field(default=-1, ge=-1, le=4)


class RepliesAsk(BaseModel):
    change: ChangeId
    texts: list[str] = Field(min_length=1, max_length=8)
    use_model: bool = False


class NoteAsk(BaseModel):
    change: ChangeId
    tags: dict[str, Tag] = Field(default_factory=dict, max_length=12)
    audience: Literal["teams", "leadership"] = "teams"
    use_model: bool = False


class IntakeAsk(BaseModel):
    engineers: int = Field(default=5, ge=1, le=12)
    use_model: bool = False


def _visitor(request):
    return request.headers.get("x-forwarded-for", "local").split(",")[0].strip()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/fleet")
def fleet():
    return {"changes": {k: v["title"] for k, v in CHANGES.items()}, "clusters": CLUSTERS,
            "replies": {k: [{"team": t, "text": x} for t, x in v] for k, v in REPLIES.items()}}


@app.post("/api/run")
def run(body: RunAsk):
    return plan.run(body.change, body.tags, body.upto)


@app.post("/api/replies")
def replies(body: RepliesAsk, request: Request):
    return read.label([t[:400] for t in body.texts], read.REPLY_LABELS, body.use_model, _visitor(request))


@app.post("/api/note")
def announcement(body: NoteAsk, request: Request):
    return note.draft(plan.build(body.change, body.tags), body.audience, body.use_model, _visitor(request))


@app.post("/api/intake")
def squad_intake(body: IntakeAsk, request: Request):
    return intake.triage(body.engineers, body.use_model, _visitor(request))


@app.get("/metrics", response_class=PlainTextResponse)
def prom():
    return metrics.render()


@app.get("/api/eval")
def eval_report():
    return evaluate()
