from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import cfn, evaluate, guard, intake, llm, rollout
from .diagnose import SAMPLES, diagnose
from .spec import validate

STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000

app = FastAPI(title="windows-fleet-rehydrate-desk", docs_url=None, redoc_url=None)


class IntakeIn(BaseModel):
    text: str = Field(max_length=1500)
    use_model: bool = True


class SpecIn(BaseModel):
    spec: dict = {}


class GuardIn(BaseModel):
    text: str = Field(max_length=90_000)


class RolloutIn(BaseModel):
    spec: dict = {}
    candidate: str = "good"
    approved: bool = False


class TriageIn(BaseModel):
    ticket: str = Field(max_length=800)
    lines: list[str] = Field(max_length=40)
    use_model: bool = True


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/intake")
def read_description(body: IntakeIn, request: Request):
    return intake.read(body.text, body.use_model, _visitor(request))


@app.post("/api/build")
def build(body: SpecIn):
    spec, notes = validate(body.spec)
    doc = cfn.template(spec)
    return {"spec": spec.public(), "notes": notes, "resources": len(doc["Resources"]), "findings": guard.check(doc),
            "artifacts": {"cloudformation": json.dumps(doc, indent=1), "jenkinsfile": cfn.jenkinsfile(spec),
                          "scp": json.dumps(cfn.guardrail_scp(), indent=1)}}


@app.get("/api/hand-built")
def hand_built():
    return {"text": json.dumps(guard.HAND_BUILT, indent=1)}


@app.post("/api/guard")
def check_template(body: GuardIn):
    try:
        doc = guard.parse(body.text)
        return {"findings": guard.check(doc)}
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(422, f"not a CloudFormation JSON template: {str(exc)[:120]}") from exc


@app.post("/api/rehydrate")
def rehydrate(body: RolloutIn):
    if body.candidate not in rollout.CANDIDATES:
        raise HTTPException(404, "unknown image")
    spec, _ = validate(body.spec)
    return rollout.rehydrate(spec, body.candidate, body.approved)


@app.get("/api/tickets")
def tickets():
    return SAMPLES


@app.post("/api/diagnose")
def troubleshoot(body: TriageIn, request: Request):
    return diagnose(body.ticket, body.lines, llm.triage(_visitor(request)) if body.use_model else None)


@app.get("/api/eval")
def run_eval():
    return evaluate.run()
