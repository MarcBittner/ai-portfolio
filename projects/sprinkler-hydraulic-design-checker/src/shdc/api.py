from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field, ValidationError

from . import dxf, evals, generate, llm, parse, review
from .golden import SAMPLES
from .hydraulics import NetworkError, solve
from .model import HAZARDS, SIZES, Design, Network

app = FastAPI(title="sprinkler-hydraulic-design-checker")
STATIC = Path(__file__).parent / "static"
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class ParseIn(BaseModel):
    text: str = Field(min_length=10, max_length=600)
    use_model: bool = False


class CalcIn(BaseModel):
    network: Network
    design: Design
    use_model: bool = False


class DxfIn(BaseModel):
    text: str = Field(min_length=20, max_length=200_000)


def _guard(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (NetworkError, ValueError, ValidationError) as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/info")
def info():
    return {"samples": SAMPLES, "gateway": bool(llm.gateway_url()), "sizes": SIZES, "hazards": HAZARDS}


@app.post("/api/parse")
def parse_text(body: ParseIn, request: Request):
    d = _guard(parse.to_params, body.text, body.use_model, _visitor(request))
    net, design = _guard(generate.build, generate.Params(**d["params"]))
    return {**d, "network": net, "design": design}


@app.post("/api/calc")
def calc(body: CalcIn):
    return _guard(solve, body.network, body.design)


@app.post("/api/review")
def review_fix(body: CalcIn, request: Request):
    fx = _guard(review.fix_search, body.network, body.design)
    words = review.word_review(fx["after"], body.design, fx["steps"], fx["solved"], body.use_model, _visitor(request))
    return {"network": fx["network"], "before": fx["before"], "after": fx["after"], "steps": fx["steps"], "solved": fx["solved"],
            "needs_layout_change": fx["needs_layout_change"], "review": words}


@app.post("/api/dxf/import")
def dxf_import(body: DxfIn):
    return _guard(dxf.parse, body.text)


@app.post("/api/dxf/export", response_class=PlainTextResponse)
def dxf_export(net: Network):
    return dxf.export(net)


@app.get("/api/eval")
def run_eval():
    if "r" not in _eval_cache:
        _eval_cache["r"] = evals.run_all()
    return _eval_cache["r"]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
