from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from embedded_analytics import auth, engine
from embedded_analytics.data import TENANTS
from embedded_analytics.spec import METRICS, SpecError, chart_kind, describe, validate
from embedded_analytics.static_guide import GUIDE

STATIC = Path(__file__).parent / "static"
MAX_PINS = 8
app = FastAPI(title="embedded-analytics-sdk")
_PINS: dict[str, list[dict]] = {t: [] for t in TENANTS}
_REPORT: dict = {}


class Token(BaseModel):
    tenant: str


class Query(BaseModel):
    question: str = Field(max_length=300)
    mode: str = "rules"


class Pin(BaseModel):
    question: str = Field(max_length=300)
    spec: dict


def tenant_of(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "missing bearer token")
    try:
        return auth.verify(authorization[7:])
    except auth.TokenError as exc:
        raise HTTPException(401, str(exc)) from exc


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/sdk.js")
def sdk():
    return FileResponse(STATIC / "sdk.js", media_type="text/javascript")


@app.get("/api/v1/tenants")
def tenants():
    return [{"id": k, "name": v["name"]} for k, v in TENANTS.items()]


@app.post("/api/v1/token")
def token(body: Token):
    """Demo only: a real host app mints this on its own server for its signed-in user."""
    try:
        return {"token": auth.mint(body.tenant), "tenant": TENANTS[body.tenant]["name"]}
    except auth.TokenError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.post("/api/v1/query")
def query(body: Query, request: Request, authorization: str | None = Header(None)):
    tenant = tenant_of(authorization)
    if body.mode not in ("rules", "ai"):
        raise HTTPException(422, "mode must be rules or ai")
    return engine.answer(body.question, tenant, body.mode, visitor(request))


@app.post("/api/v1/export")
def export(body: Query, request: Request, authorization: str | None = Header(None)):
    res = query(body, request, authorization)
    if res["status"] != "ok":
        raise HTTPException(422, res.get("message", "nothing to export"))
    return Response(engine.to_csv(res), media_type="text/csv",
                    headers={"content-disposition": 'attachment; filename="report.csv"'})


@app.get("/api/v1/pins")
def pins(authorization: str | None = Header(None)):
    tenant = tenant_of(authorization)
    out = []
    for p in _PINS[tenant]:
        spec = validate(p["spec"])
        rows, sql = engine.execute(spec, tenant)
        out.append({"id": p["id"], "question": p["question"], "spec": p["spec"], "rows": rows,
                    "sql": sql, "chart": chart_kind(spec), "title": describe(spec),
                    "metric_label": METRICS[spec.metric][0],
                    "summary": engine.code_summary(spec, rows)})
    return out


@app.post("/api/v1/pins")
def pin(body: Pin, authorization: str | None = Header(None)):
    tenant = tenant_of(authorization)
    try:
        spec = validate(body.spec)
    except SpecError as exc:
        raise HTTPException(422, str(exc)) from exc
    if len(_PINS[tenant]) >= MAX_PINS:
        raise HTTPException(409, f"a dashboard holds at most {MAX_PINS} reports")
    pid = max((p["id"] for p in _PINS[tenant]), default=0) + 1
    _PINS[tenant].append({"id": pid, "question": body.question, "spec": spec.to_dict()})
    return {"id": pid}


@app.delete("/api/v1/pins/{pid}")
def unpin(pid: int, authorization: str | None = Header(None)):
    tenant = tenant_of(authorization)
    _PINS[tenant] = [p for p in _PINS[tenant] if p["id"] != pid]
    return {"ok": True}


@app.get("/api/v1/eval")
def eval_report():
    from embedded_analytics import evaluate

    if not _REPORT:
        _REPORT.update(evaluate.run())
    return JSONResponse(_REPORT)


@app.get("/api/v1/guide")
def guide():
    return GUIDE

