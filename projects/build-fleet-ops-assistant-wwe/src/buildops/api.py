import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from buildops import __version__, analyse, engine, evaluate, model, store

HERE = Path(__file__).parent
app = FastAPI(title="build-fleet-ops-assistant-wwe", version=__version__)
_eval_cache: dict = {}


class Explain(BaseModel):
    use_model: bool = False
    simulate_bad: bool = False


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "builders": len(engine.farm().builders)}


@app.get("/api/analyze")
def analyze() -> dict:
    return engine.analyze()


@app.get("/api/farm")
def farm() -> dict:
    fm = engine.farm()
    rows = []
    for b, pool in sorted(fm.builders.items()):
        bs = [x for x in fm.builds if x.builder == b]
        errs: dict[str, int] = {}
        for x in bs:
            if x.error:
                errs[x.error] = errs.get(x.error, 0) + 1
        rows.append({"id": b, "pool": pool, "builds": len(bs), "failed": sum(errs.values()),
                     "top_error": max(errs, key=errs.get) if errs else None})
    return {"pools": analyse.pools(fm), "builders": rows}


@app.get("/api/handover")
def handover() -> dict:
    return engine.handover()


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
