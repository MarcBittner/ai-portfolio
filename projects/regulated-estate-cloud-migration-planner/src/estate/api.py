from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import evaluate as ev
from . import llm, plan
from .data import BAD_TERRAFORM, SAMPLES, sample
from .lint import lint
from .model import Estate, EstateError

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000

app = FastAPI(title="legacy-estate-aws-cutover-planner", docs_url=None, redoc_url=None)


class PlanIn(BaseModel):
    sample: str = "payments"
    estate: dict | None = None
    use_model: bool = True


class LintIn(BaseModel):
    text: str


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


def _estate(body: PlanIn) -> Estate:
    if body.estate is not None:
        doc = body.estate
    elif body.sample in SAMPLES:
        doc = sample(body.sample)
    else:
        raise HTTPException(404, "unknown sample")
    try:
        return Estate.parse(doc)
    except EstateError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample/{name}")
def get_sample(name: str):
    if name == "terraform":
        return {"text": BAD_TERRAFORM}
    if name not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    return sample(name)


@app.post("/api/plan")
def make_plan(body: PlanIn, request: Request):
    est = _estate(body)
    ask = llm.classifier(_visitor(request)) if body.use_model else None
    return plan.build(est, ask)


@app.post("/api/summary")
def summary(body: PlanIn, request: Request):
    est = _estate(body)
    p = plan.build(est, None)
    out = llm.narrate(p, _visitor(request)) if body.use_model else llm.Narration(
        llm.template(p), "offline", "deterministic template (model switched off)", True)
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/lint")
def lint_text(body: LintIn):
    if len(body.text) > 100_000:
        raise HTTPException(413, "too large")
    return {"findings": [f.public() for f in lint(body.text)]}


@app.get("/api/eval")
def run_eval():
    return ev.run()


