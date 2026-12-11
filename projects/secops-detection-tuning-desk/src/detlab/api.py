import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from detlab import __version__, engine, evaluate, model, store

HERE = Path(__file__).parent
app = FastAPI(title="secops-detection-tuning-desk", version=__version__)
_eval_cache: dict = {}


class DraftIn(BaseModel):
    threat: str | None = None
    text: str = Field("", max_length=400)
    use_model: bool = True


class RuleIn(BaseModel):
    rule: dict
    threat: str | None = None
    replay: str = "train"


class TriageIn(BaseModel):
    rule: dict
    threat: str
    index: int
    replay: str = "holdout"
    use_model: bool = True
    simulate_bad: bool = False


class Decision(BaseModel):
    approve: bool


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/overview")
def overview() -> dict:
    return engine.overview()


@app.get("/api/threats")
def threats() -> list[dict]:
    return engine.threats()


@app.post("/api/draft")
def draft(body: DraftIn, request: Request) -> dict:
    res = engine.draft(body.threat, body.text, body.use_model, _visitor(request))
    if "error" in res and "threat" not in res:
        raise HTTPException(422, res["error"])
    return res


@app.post("/api/backtest")
def backtest(body: RuleIn) -> dict:
    return engine.backtest(body.rule, body.threat, body.replay)


@app.post("/api/tune")
def tune(body: RuleIn) -> dict:
    return engine.do_tune(body.rule, body.threat or "")


@app.post("/api/triage")
def triage(body: TriageIn, request: Request) -> dict:
    res = engine.do_triage(body.rule, body.threat, body.index, body.replay, body.use_model, body.simulate_bad,
                           _visitor(request))
    if res is None:
        raise HTTPException(404, "no such alert")
    return res


@app.post("/api/propose")
def propose(body: RuleIn) -> dict:
    if not body.threat:
        raise HTTPException(422, "threat required")
    return engine.propose(body.rule, body.threat)


def _result(res: tuple[dict | None, str]) -> dict:
    p, err = res
    if p is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return p


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    return _result(engine.decide(pid, body.approve))


@app.post("/api/proposals/{pid}/apply")
def apply(pid: str) -> dict:
    return _result(engine.apply(pid))


@app.get("/api/audit")
def audit() -> list[dict]:
    return list(store.AUDIT)[:40]


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval_cache:
        _eval_cache["r"] = evaluate.run()
    return _eval_cache["r"]


@app.get("/api/ops")
def ops() -> dict:
    return {"version": __version__, "uptime_s": int(time.time() - store.STARTED),
            "gateway_configured": bool(model.gateway_url()), "counters": store.COUNTERS}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
