import contextlib
import dataclasses
import functools
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import fleet as infra
from .net import Link, tc_commands
from .rehearsal import CLASSES, Scenario, rehearse

STATIC = Path(__file__).parent / "static"
FLEET = infra.Fleet()
ONE_AT_A_TIME = threading.Lock()
TOTALS = {"rehearsals": 0, "rounds_thrown_away": 0}


class ScenarioIn(BaseModel):
    aws: int = Field(3, ge=0, le=10)
    gcp: int = Field(3, ge=0, le=10)
    azure: int = Field(2, ge=0, le=10)
    consumer: int = Field(24, ge=1, le=80)
    uplink_mbps: float = Field(25, ge=2, le=500)
    latency_ms: float = Field(90, ge=1, le=500)
    loss_pct: float = Field(1, ge=0, le=8)
    churn_per_hour: float = Field(2, ge=0, le=12)
    checkpoint_every: int = Field(5, ge=1, le=20)
    quorum_pct: int = Field(75, ge=50, le=100)
    crash_coordinator: bool = True
    corrupt_newest: bool = False
    seed: int = Field(7, ge=0, le=10_000)


class FleetIn(BaseModel):
    aws: int = Field(ge=0, le=infra.MAX_PER_CLOUD)
    gcp: int = Field(ge=0, le=infra.MAX_PER_CLOUD)
    azure: int = Field(ge=0, le=infra.MAX_PER_CLOUD)


class PlanIn(BaseModel):
    base_serial: int
    create: dict[str, int]
    destroy: dict[str, int]


@functools.lru_cache(maxsize=32)
def _compute(s: Scenario) -> dict:
    result = rehearse(s)
    TOTALS["rehearsals"] += 1
    TOTALS["rounds_thrown_away"] += sum(r["restarts"] for r in result.values())
    return result


def _cached(s: Scenario) -> dict:
    with ONE_AT_A_TIME:
        return _compute(s)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_cached, args=(Scenario(),), daemon=True).start()
    yield


app = FastAPI(title="Swarm training rehearsal", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/rehearse")
def run(body: ScenarioIn) -> dict:
    scenario = Scenario(**body.model_dump())
    return {"scenario": dataclasses.asdict(scenario), "results": _cached(scenario)}


@app.post("/api/shaping")
def shaping(body: ScenarioIn) -> dict:
    out = {}
    for kind, (bw, lat, loss, _, _) in CLASSES.items():
        link = Link(body.uplink_mbps * bw, body.uplink_mbps * bw * 4, body.latency_ms * lat,
                    body.loss_pct / 100 * loss)
        out[kind] = {"effective_up_mbps": round(link.rate_mbps(True), 1), "commands": tc_commands(link)}
    return out


@app.get("/api/fleet")
def fleet_state() -> dict:
    return FLEET.state()


@app.post("/api/fleet/plan")
def fleet_plan(body: FleetIn) -> dict:
    return dataclasses.asdict(FLEET.plan(body.model_dump()))


@app.post("/api/fleet/apply")
def fleet_apply(body: PlanIn) -> dict:
    changes = [*body.create.items(), *body.destroy.items()]
    if any(c not in infra.CLOUDS or not 0 < n <= infra.MAX_PER_CLOUD for c, n in changes):
        raise HTTPException(422, "unknown cloud or node count out of range")
    try:
        return FLEET.apply(infra.Plan(body.base_serial, body.create, body.destroy))
    except infra.StaleState as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/fleet/reset")
def fleet_reset() -> dict:
    FLEET.reset()
    return FLEET.state()


@app.post("/api/fleet/terraform")
def fleet_terraform(body: FleetIn) -> dict:
    return infra.terraform(body.model_dump())


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    lines = [f"# TYPE swarm_{k}_total counter\nswarm_{k}_total {v}" for k, v in TOTALS.items()]
    lines.append(f"# TYPE swarm_fleet_state_serial gauge\nswarm_fleet_state_serial {FLEET.serial}")
    return "\n".join(lines) + "\n"
