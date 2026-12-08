"""FastAPI app: read a notice, forecast the day, compare scaling strategies, gate and approve the plan."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ccuplan import __version__, data, evaluate, events, forecast, gateway, plan, sim
from ccuplan.samples import SAMPLES, TRUTH

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="game-ccu-forecast-planner", version=__version__)
AUDIT: list[dict] = []


class NoticeIn(BaseModel):
    text: str = Field(min_length=5, max_length=500)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class PlanIn(BaseModel):
    text: str | None = Field(default=None, max_length=500)
    event: dict | None = None
    sample: str | None = None
    cloud: str = Field(default="aws", pattern="^(aws|gcp)$")
    headroom: float = Field(default=0.15, ge=0, le=0.6)
    spot_share: float = Field(default=0.3, ge=0, le=0.9)
    budget_usd: int = Field(default=900, ge=50, le=100000)


class DecideIn(PlanIn):
    decision: str = Field(pattern="^(approve|reject)$")
    approver: str = Field(default="on-call engineer", max_length=60)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _event(body: PlanIn) -> dict | None:
    """The event is re-derived from the notice text, never trusted from the client's numbers alone."""
    if not body.text:
        return None
    read = events.rules_read(body.text)
    if body.event:
        read = {"event": True, "kind": body.event.get("kind"), "day": body.event.get("day"),
                "start": "{:02d}:{:02d}".format(*divmod(int(body.event.get("start_min", -1)), 60)),
                "duration_min": body.event.get("duration_min"),
                "multiplier": body.event.get("multiplier")}
    return events.check(body.text, read)["event"]


def build(body: PlanIn) -> dict:
    ev = _event(body)
    day = data.DAYS.index(data.PLAN_DAY)
    base = forecast.baseline(day)
    fc = forecast.with_events(base, [ev] if ev else [])
    actual = data.actual_day(TRUTH.get(body.sample or "", [ev] if ev else []))
    report = sim.compare(actual, fc, body.headroom, body.spot_share)
    rows = plan.schedule(fc, body.headroom)
    checks = plan.gate(rows, fc, report[body.cloud]["predictive"], body.budget_usd, body.spot_share)
    return {"event": ev, "cloud": body.cloud,
            "series": {"actual": [round(v) for v in actual], "forecast": [round(v) for v in fc],
                       "baseline": [round(v) for v in base],
                       "capacity": {s: [p["capacity"] for p in r["trace"]] for s, r in report[body.cloud].items()}},
            "report": {c: {s: {k: v for k, v in r.items() if k != "trace"} for s, r in x.items()} for c, x in report.items()},
            "forecast_error_pct": round(forecast.mape(fc, actual), 1),
            "schedule": rows, "scaledobject": plan.scaled_object(rows),
            "terraform": plan.terraform(body.cloud, rows, body.spot_share),
            "gate": checks, "gate_ok": all(c["ok"] for c in checks)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/config")
def config() -> dict:
    return {"llm_gateway": gateway.configured(), "samples": SAMPLES, "clouds": sim.CLOUDS, "plan_day": data.PLAN_DAY,
            "past_events": data.PAST_EVENTS}


@app.post("/api/read")
def read(body: NoticeIn, req: Request) -> dict:
    return events.read_notice(body.text, body.engine, _visitor(req))


@app.post("/api/plan")
def make_plan(body: PlanIn) -> dict:
    return build(body)


@app.post("/api/decide")
def decide(body: DecideIn) -> dict:
    p = build(body)
    if body.decision == "approve" and not p["gate_ok"]:
        failed = "; ".join(f"{c['check']}: {c['detail']}" for c in p["gate"] if not c["ok"])
        _log(body, "blocked", failed)
        raise HTTPException(409, f"the gate refuses this plan: {failed}")
    note = "applied (simulated)" if body.decision == "approve" else "rejected"
    _log(body, note, f"{body.cloud}, peak {max(r['nodes'] for r in p['schedule'])} nodes, "
                     f"${p['report'][body.cloud]['predictive']['cost_usd']:,} for the day")
    return {"status": note, "audit": AUDIT[-10:]}


def _log(body: DecideIn, status: str, detail: str) -> None:
    AUDIT.append({"n": len(AUDIT) + 1, "who": body.approver, "status": status, "detail": detail})
    del AUDIT[:-200]


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
