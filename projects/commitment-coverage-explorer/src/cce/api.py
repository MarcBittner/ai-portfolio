from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import domain, experiment, explain

app = FastAPI(title="Commitment coverage explorer")
STATIC = Path(__file__).parent / "static"


def _visitor(request: Request, response: Response) -> str:
    vid = request.cookies.get("cce_vid")
    if not vid:
        vid = uuid4().hex[:12]
        response.set_cookie("cce_vid", vid, max_age=86400 * 30, samesite="lax")
    return vid


def _term(term: str) -> str:
    if term not in domain.TERMS:
        raise HTTPException(422, "unknown term")
    return term


class ExplainIn(BaseModel):
    metric: str
    term: str = "1y"
    drop: float = Field(0.0, ge=0, le=0.6)
    use_model: bool = True


class EventIn(BaseModel):
    event: str


class FlagIn(BaseModel):
    mode: str


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": explain.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview():
    return domain.overview()


@app.get("/api/recommend")
def recommend(request: Request, response: Response, term: str = "1y", drop: float = 0.0):
    if not 0 <= drop <= 0.6:
        raise HTTPException(422, "drop must be between 0 and 0.6")
    rec = domain.recommend(_term(term), drop)
    vid = _visitor(request, response)
    return {**rec, "arm": experiment.arm(vid), "flag": experiment.FLAG}


@app.post("/api/explain")
def explain_metric(body: ExplainIn, request: Request, response: Response):
    ms = domain.all_metrics(_term(body.term), body.drop)
    if body.metric not in ms:
        raise HTTPException(404, "unknown metric")
    m = ms[body.metric]
    return {"metric": m, **explain.explain(m, body.use_model, _visitor(request, response))}


@app.post("/api/event")
def event(body: EventIn, request: Request, response: Response):
    if body.event not in experiment.EVENTS:
        raise HTTPException(422, "unknown event")
    return {"arm": experiment.record(_visitor(request, response), body.event)}


@app.get("/api/experiment")
def experiment_results():
    return experiment.results()


@app.post("/api/flag")
def set_flag(body: FlagIn):
    if body.mode not in experiment.MODES:
        raise HTTPException(422, "mode must be off, on or experiment")
    experiment.FLAG["mode"] = body.mode
    return experiment.FLAG


@app.post("/api/reset")
def reset():
    experiment.FLAG["mode"] = "experiment"
    for a in experiment.LIVE.values():
        for k in a:
            a[k] = 0
    return {"ok": True}
