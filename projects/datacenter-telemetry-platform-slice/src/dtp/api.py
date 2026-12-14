from __future__ import annotations

import statistics
import threading
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import auth, data, model, tools
from .ingest import ingest as run_ingest
from .repo import Scope, window

app = FastAPI(
    title="Data-centre telemetry platform slice",
    version="2.0.0",
    description="Versioned asset model, tenant isolation at the data layer, latency-gated telemetry retrieval, LLM tool interface.",
)
DB = data.build()
LOCK = threading.Lock()
STATIC = Path(__file__).parent / "static"
LATENCY_TARGET_MS = {"live_console_6h": 25.0, "analytical_72h": 150.0}


def scope_for(authorization: str = Header(default="")) -> tuple[Scope, dict]:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "bearer token required")
    try:
        claims = auth.verify(authorization[7:], set(data.TENANTS))
    except auth.AuthError as e:
        raise HTTPException(401, str(e)) from e
    return Scope(DB, claims["tenant"]), claims


def writer(ctx=Depends(scope_for)):
    if ctx[1].get("scope") != "write":
        raise HTTPException(403, "write scope required")
    return ctx[0]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


class TokenReq(BaseModel):
    tenant: str
    scope: str = "read"


@app.post("/demo/token")
def demo_token(r: TokenReq):
    if r.tenant not in data.TENANTS or r.scope not in ("read", "write"):
        raise HTTPException(400, "unknown tenant or scope")
    return {"token": auth.issue(r.tenant, r.scope), "claims": {"tenant": r.tenant, "scope": r.scope, "ttl_s": 3600}}


@app.get("/demo/tenants")
def demo_tenants():
    return {"tenants": data.TENANTS, "window": dict(zip(("start", "end"), window(), strict=True))}


def _asset_v2(scope: Scope, asset_id: str) -> dict:
    row = scope.asset(asset_id)
    if not row:
        raise HTTPException(404, "not found")
    return model.asset_v2(row, scope.path(asset_id))


@app.get("/v2/assets")
def assets_v2(type: str | None = None, ctx=Depends(scope_for)):
    s = ctx[0]
    return {"version": 2, "assets": [model.asset_v2(r, s.path(r[0])) for r in s.assets() if type in (None, r[2])]}


@app.get("/v2/assets/{asset_id}")
def asset_v2(asset_id: str, ctx=Depends(scope_for)):
    s = ctx[0]
    out = _asset_v2(s, asset_id)
    out["children"] = s.children(asset_id)
    out["points"] = [{"id": p[0], "metric": p[2], "unit": p[3]} for p in s.points(asset_id)]
    return out


@app.get("/v1/assets")
def assets_v1(ctx=Depends(scope_for)):
    s = ctx[0]
    return {
        "version": 1,
        "deprecated": "sunset 2027-06; use /v2/assets",
        "assets": [model.asset_v1(model.asset_v2(r, s.path(r[0]))) for r in s.assets()],
    }


@app.get("/v1/assets/{asset_id}")
def asset_v1(asset_id: str, ctx=Depends(scope_for)):
    return model.asset_v1(_asset_v2(ctx[0], asset_id))


@app.get("/v2/model")
def model_info(ctx=Depends(scope_for)):
    s = ctx[0]
    broken = []
    for r in s.assets():
        v2 = model.asset_v2(r, s.path(r[0]))
        v1 = {"id": r[0], "name": r[3], "kind": r[2], "site": s.path(r[0])[0]}
        broken += model.compatible(v1, v2)
    return {"versions": model.VERSIONS, "v1_clients_broken_by_v2": len(broken), "assets_checked": len(s.assets())}


@app.get("/v2/points/{point_id}/series")
def series(point_id: str, hours: int = Query(6, ge=1, le=72), plan: str = "auto", ctx=Depends(scope_for)):
    s = ctx[0]
    if not s.point(point_id):
        raise HTTPException(404, "not found")
    _, end = window()
    return {"point_id": point_id, **s.series(point_id, end - hours * 3600, end, plan)}


def _bench(s: Scope, point_id: str, hours: int, plan: str, reps: int = 25) -> dict:
    _, end = window()
    times = [s.series(point_id, end - hours * 3600, end, plan)["ms"] for _ in range(reps)]
    rows = len(s.series(point_id, end - hours * 3600, end, plan)["rows"])
    times.sort()
    return {
        "plan": plan,
        "hours": hours,
        "rows": rows,
        "p50_ms": round(statistics.median(times), 3),
        "p95_ms": round(times[int(reps * 0.95) - 1], 3),
    }


@app.get("/v2/bench")
def bench(ctx=Depends(scope_for)):
    s = ctx[0]
    pid = next(p[0] for a in s.assets() if a[2] == "rack" for p in s.points(a[0]) if p[2] == "temp_c")
    cases = [
        ("live console: last 6 h, raw", "live_console_6h", _bench(s, pid, 6, "raw")),
        ("analytical: last 72 h, hourly rollup", "analytical_72h", _bench(s, pid, 72, "rollup")),
        ("analytical: last 72 h, raw scan (what the rollup avoids)", "analytical_72h", _bench(s, pid, 72, "raw")),
    ]
    out = [{"label": lbl, "target_ms": LATENCY_TARGET_MS[k], "pass": r["p95_ms"] <= LATENCY_TARGET_MS[k], **r} for lbl, k, r in cases]
    return {
        "point_id": pid,
        "readings_in_tenant": s.reading_count(),
        "cases": out,
        "note": "In-memory SQLite stand-in; the plan choice (raw vs pre-aggregated) is the part that carries over to TimescaleDB or ClickHouse.",
    }


class Batch(BaseModel):
    readings: list[dict]


@app.post("/v2/ingest")
def ingest_endpoint(b: Batch, s: Scope = Depends(writer)):
    with LOCK:
        out = run_ingest(s, b.readings)
        DB.commit()
    return out


@app.get("/v2/dead-letters")
def dead(ctx=Depends(scope_for)):
    return {"dead_letters": [{"ts": t, "reason": r, "body": b} for t, r, b in ctx[0].dead_letters()]}


@app.get("/v2/tools")
def list_tools(_=Depends(scope_for)):
    return {"tools": tools.TOOLS}


class ToolCall(BaseModel):
    name: str
    arguments: dict = {}


@app.post("/v2/tools/call")
def tool_call(c: ToolCall, ctx=Depends(scope_for)):
    try:
        return {"tool": c.name, "result": tools.call(ctx[0], c.name, c.arguments)}
    except tools.ToolError as e:
        raise HTTPException(404, str(e)) from e


class Ask(BaseModel):
    question: str
    use_model: bool = False


@app.post("/v2/assistant/ask")
def assistant(a: Ask, ctx=Depends(scope_for), x_visitor_id: str = Header(default="")):
    return tools.ask(ctx[0], a.question[:300], a.use_model, x_visitor_id)


@app.get("/demo/checks")
def checks():
    """Isolation and contract checks, run live against the same data layer."""
    out = []
    names = list(data.TENANTS)
    a, b = Scope(DB, names[0]), Scope(DB, names[1])
    foreign = next(r[0] for r in b.assets() if r[2] == "rack")
    own = next(r[0] for r in a.assets() if r[2] == "rack")

    def add(name, expected, actual):
        out.append({"check": name, "expected": expected, "actual": actual, "pass": expected == actual})

    add("tenant A cannot read tenant B's asset by id", None, a.asset(foreign))
    add("tenant A's asset list contains none of tenant B's ids", 0, len({r[0] for r in a.assets()} & {r[0] for r in b.assets()}))
    add("tenant A cannot read tenant B's series", [], a.series(f"{foreign}.temp_c", *window())["rows"])
    add("tenant A's own series is readable", True, len(a.series(f"{own}.temp_c", window()[1] - 3600, window()[1])["rows"]) > 0)
    add("tenant A's tool call for B's asset is refused", "refused", _refused(a, foreign))
    add("tenant A's ingest into B's point is a dead letter", "unknown_point", _foreign_ingest(a, foreign))
    for t in (a, b):
        add(
            f"{t.tenant}: readings visible equal readings stored",
            t.reading_count(),
            DB.execute("SELECT count(*) FROM reading WHERE tenant_id = ?", (t.tenant,)).fetchone()[0],
        )
    try:
        auth.verify(auth.issue(names[0]).rsplit(".", 1)[0] + ".AAAA", set(names))
        add("a token with a forged signature is rejected", "rejected", "accepted")
    except auth.AuthError:
        add("a token with a forged signature is rejected", "rejected", "rejected")
    try:
        auth.verify(auth.issue(names[0], ttl=-10), set(names))
        add("an expired token is rejected", "rejected", "accepted")
    except auth.AuthError:
        add("an expired token is rejected", "rejected", "rejected")
    return {"checks": out, "passed": sum(c["pass"] for c in out), "total": len(out)}


def _refused(s: Scope, asset: str) -> str:
    try:
        tools.call(s, "latest_reading", {"asset_id": asset, "metric": "temp_c"})
        return "answered"
    except tools.ToolError:
        return "refused"


def _foreign_ingest(s: Scope, asset: str) -> str:
    with LOCK:
        res = run_ingest(s, [{"point_id": f"{asset}.temp_c", "ts": window()[1] + 60, "value": 25.0, "unit": "C"}])
        DB.commit()
    return next(iter(res["reasons"]), "accepted")
