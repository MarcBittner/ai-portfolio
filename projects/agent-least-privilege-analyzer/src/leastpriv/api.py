from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from leastpriv import __version__, data, engine, llm
from leastpriv.evaluate import evaluate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-least-privilege-analyzer", version=__version__)


class AnalyzeBody(BaseModel):
    keep: list[str] = Field(default_factory=list, max_length=20)


def _role(name: str) -> dict:
    if name not in data.ROLES:
        raise HTTPException(404, "unknown role")
    return data.ROLES[name]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/roles")
def roles():
    return [{"name": n, "kind": r["kind"], "owner": r["owner"], "tenant": r["tenant"], "tags": r["tags"],
             "events": engine.events(n), "grants": r["grants"]} for n, r in data.ROLES.items()]


@app.post("/api/analyze/{name}")
def analyze(name: str, body: AnalyzeBody):
    """`keep` goes through the same gate as the model's picks, so a client cannot add a grant the gate refuses."""
    role = _role(name)
    verdict = llm.gate(name, body.keep)
    policy = engine.propose(name, verdict["accepted"])
    return {"unused": engine.unused_actions(name), "policy": policy, "diff": engine.diff(role["grants"], policy, name),
            "replay": engine.replay(name, policy), "summary": engine.summary(name, policy),
            "kept": verdict["accepted"], "refused": verdict["rejected"]}


@app.post("/api/review/{name}")
def review(name: str, request: Request):
    _role(name)
    return llm.review(name, _visitor(request))


@app.get("/api/detections")
def detections():
    return engine.detections()


@app.get("/api/drift")
def drift():
    return [d for name in data.ROLES for d in engine.drift(name)]


@app.get("/api/eval")
def eval_table():
    return evaluate()
