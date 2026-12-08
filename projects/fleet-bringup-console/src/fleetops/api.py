import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from fleetops import __version__, engine, evaluate, model, store

HERE = Path(__file__).parent
app = FastAPI(title="fleet-bringup-console", version=__version__)
_eval_cache: dict = {}


class Explain(BaseModel):
    use_model: bool = False
    simulate_bad: bool = False


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "servers": len(engine.fleet().servers)}


@app.get("/api/analyze")
def analyze() -> dict:
    return engine.analyze()


@app.get("/api/fleet")
def fleet() -> list[dict]:
    return [{"id": s.id, "rack": s.rack, "cls": s.cls, "bmc_fw": s.bmc_fw, "image": s.image,
             "state": s.state, "attempts": len(s.attempts),
             "last_error": s.attempts[-1]["error"] or next(
                 (a["error"] for a in s.attempts if a["error"]), None)} for s in engine.fleet().servers]


@app.post("/api/findings/{fid}/explain")
def explain(fid: str, body: Explain, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    res = engine.explain(fid, body.use_model, body.simulate_bad, visitor.split(",")[0].strip())
    if res is None:
        raise HTTPException(404, "unknown finding")
    return res


def _result(res: tuple[dict | None, str], code: int = 409) -> dict:
    p, err = res
    if p is None:
        raise HTTPException(404 if err.startswith("unknown") else code, err)
    return p


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    return _result(store.decide(pid, body.approve))


@app.post("/api/proposals/{pid}/apply")
def apply(pid: str) -> dict:
    return _result(store.apply(pid))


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
