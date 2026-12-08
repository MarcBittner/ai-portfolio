from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from socpilot import __version__, data, evaluate, monitor, readiness, triage

HERE = Path(__file__).parent
app = FastAPI(title="soc-pilot-deployment-desk", version=__version__)
_cache: dict = {}


class TriageIn(BaseModel):
    alert_id: str
    use_model: bool = False


class ReviewIn(BaseModel):
    profile: str


class SizeIn(BaseModel):
    profile: str
    dedupe: bool = False
    only_unclear: bool = False


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/alerts")
def alerts() -> list[dict]:
    return [data.public(a) for a in data.guided()]


@app.post("/api/triage")
def do_triage(body: TriageIn, request: Request) -> dict:
    a = next((x for x in data.guided() if x["id"] == body.alert_id), None)
    if a is None:
        raise HTTPException(404, "no such alert")
    res = triage.triage(a, body.use_model, _visitor(request))
    res["truth"] = a["truth"]
    return res


@app.get("/api/profiles")
def profiles() -> dict:
    return {k: v["name"] for k, v in readiness.PROFILES.items()}


@app.post("/api/review")
def review(body: ReviewIn) -> dict:
    p = readiness.PROFILES.get(body.profile)
    if p is None:
        raise HTTPException(404, "no such profile")
    return {"network": p, **readiness.review(p)}


@app.post("/api/size")
def size(body: SizeIn) -> dict:
    p = readiness.PROFILES.get(body.profile)
    if p is None:
        raise HTTPException(404, "no such profile")
    return readiness.capacity(p, body.dedupe, body.only_unclear)


@app.get("/api/monitor")
def monitoring() -> dict:
    if "m" not in _cache:
        _cache["m"] = monitor.report()
    return _cache["m"]


@app.get("/api/eval")
def eval_() -> dict:
    if "e" not in _cache:
        _cache["e"] = evaluate.run()
    return _cache["e"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
