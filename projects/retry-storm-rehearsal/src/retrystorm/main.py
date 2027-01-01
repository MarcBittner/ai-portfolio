"""The web service. It keeps nothing: each answer is worked out from what the page sends."""

import json
import os
import threading
from dataclasses import asdict, replace
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from . import advice
from .engine import TooLarge, event_budget, run
from .manifests import Facts, ManifestError, parse, sample
from .model import Outcome, Trigger

MAX_BODY = 200_000
# Two replays at a time keep the page quick for the others on half a processor.
TURNS = threading.BoundedSemaphore(2)
HERE = Path(__file__).parent


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)


class TriggerIn(_Strict):
    kind: Literal["slow", "pods", "spike"] = Field("slow", title="What goes wrong")
    factor: float = Field(4, ge=1, le=100, title="How much")
    seconds: float = Field(45, ge=1, le=300, title="Lasts")


class Case(_Strict):
    manifests: str = Field(title="Manifests")
    rate: float = Field(280, ge=1, le=1_000_000, title="Requests per second")
    service_ms: float = Field(80, ge=1, le=60_000, title="One call takes")
    client_tries: int = Field(3, ge=1, le=10, title="Client tries")
    client_timeout_s: float = Field(30, ge=0.1, le=600, title="Client timeout")
    client_backoff_s: float = Field(0.5, ge=0.01, le=60, title="Client waits before a retry")
    good_within_s: float = Field(5, ge=0.1, le=60, title="Good answer within")
    slots_per_pod: int | None = Field(None, ge=1, le=10_000, title="One pod handles at once")
    slo: float = Field(99.9, ge=50, le=99.999, title="SLO")
    pod_cost: float = Field(150, ge=0, le=1_000_000, title="Cost of one pod a month")
    act_after: float = Field(120, ge=5, le=600, title="You act after")
    trigger: TriggerIn = TriggerIn()

    def facts(self) -> Facts:
        return Facts(
            self.rate,
            self.service_ms,
            self.client_tries,
            self.client_timeout_s,
            self.client_backoff_s,
            self.good_within_s,
            self.slots_per_pod,
        )

    def what_fails(self) -> Trigger:
        return Trigger(self.trigger.kind, self.trigger.factor, self.trigger.seconds)


app = FastAPI(title="Retry storm rehearsal")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"error": "That is too much text. Paste only the services in the chain."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def bad_field(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    names = {**_titles(Case), **_titles(TriggerIn)}
    field = next((names[p] for p in reversed(first["loc"]) if p in names), "The request")
    why = first["msg"].replace("Input should be ", "must be ").replace("Field required", "is missing")
    return JSONResponse({"error": f"{field}: {why}."}, 422)


def _titles(model: type[BaseModel]) -> dict[str, str]:
    return {k: f.title for k, f in model.model_fields.items() if f.title}


@app.exception_handler(ManifestError)
@app.exception_handler(TooLarge)
async def bad_case(_: Request, e: ValueError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(HTTPException)
async def other(_: Request, e: HTTPException):
    return JSONResponse({"error": str(e.detail)}, e.status_code)


@app.exception_handler(Exception)
async def unexpected(_: Request, e: Exception):
    return JSONResponse({"error": "The replay failed on this input. Reset the sample data and try again."}, 500)


def _series(out: Outcome) -> dict:
    b = out.buckets
    return {
        "recovered": out.recovered,
        "recovery_s": out.recovery_s,
        "trigger_end": out.trigger_end,
        "bad": out.bad,
        "series": {
            "start": [x.start for x in b],
            "arrived": [x.arrived / 5 for x in b],
            "good": [x.good / 5 for x in b],
            "calls": [x.calls for x in b],
            "waiting": [x.waiting for x in b],
        },
    }


@lru_cache(64)
def _rehearse(case: Case) -> dict:
    with TURNS, event_budget():
        look = advice.rehearse(case.manifests, case.facts(), case.what_fails(), case.slo)
    got = look.reading
    pool = got.system.pool
    return {
        "layers": [asdict(x) for x in got.layers],
        "pool": {"name": got.pool_name, "pods": pool.pods, "slots_per_pod": pool.slots_per_pod}
        | {"backlog_per_pod": pool.backlog_per_pod, "capacity": look.capacity},
        "cap": {"connections": pool.conn_limit, "pending": pool.pending_limit} if pool.conn_limit else None,
        "caller": got.caller_name,
        "callers": got.callers,
        "ready_s": got.ready_s,
        "calls_on_paper": look.calls_on_paper,
        "calls_per_request": look.calls_per_request,
        "safe_rate": look.safe_rate,
        "minutes_to_empty": look.minutes_to_empty,
        "budget_used": look.budget_used,
        "notes": got.notes,
        "outcome": _series(look.outcome),
    }


@lru_cache(64)
def _tipping(case: Case) -> dict:
    with TURNS, event_budget():
        return {"seconds": advice.tipping_point(case.manifests, case.facts(), case.what_fails())}


@lru_cache(64)
def _holds(case: Case) -> dict:
    with TURNS, event_budget():
        return {"rate": advice.holds_to(case.manifests, case.facts(), case.what_fails())}


@lru_cache(64)
def _ways(case: Case) -> dict:
    with TURNS, event_budget():
        ways = advice.ways_out(case.manifests, case.facts(), case.what_fails(), case.act_after)
    return {"ways": [{**_flat(w), "outcome": _series(w.outcome)} for w in ways]}


@lru_cache(32)
def _fixes(case: Case) -> dict:
    with TURNS, event_budget():
        fixes = advice.fixes(case.manifests, case.facts(), case.what_fails(), case.pod_cost)
    return {"fixes": [{**_flat(f), "outcome": _series(f.outcome) if f.outcome else None} for f in fixes]}


def _flat(x) -> dict:
    return {k: (asdict(v) if hasattr(v, "__dataclass_fields__") else v) for k, v in vars(x).items() if k != "outcome"}


# These two do not wait for a thread, so they answer while replays queue up.
@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
async def get_sample():
    return Case(manifests=sample())


@app.post("/api/rehearse")
def post_rehearse(case: Case):
    return _rehearse(case)


@app.post("/api/tipping")
def post_tipping(case: Case):
    return _tipping(case)


@app.post("/api/ways-out")
def post_ways(case: Case):
    return _ways(case)


@app.post("/api/fixes")
def post_fixes(case: Case):
    return _fixes(case)


@app.post("/api/holds-to")
def post_holds(case: Case):
    return _holds(case)


@app.get("/api/measured")
def get_measured():
    return _measured()


@lru_cache(1)
def _measured() -> dict:
    data = json.loads((HERE / "measured.json").read_text())
    runs = []
    for r in data["runs"]:
        system = parse(sample(), Facts()).system
        if r["cap"]:
            conn, pending = (n * r["scale"] for n in r["cap"])
            system = replace(system, pool=replace(system.pool, conn_limit=conn, pending_limit=pending))
        out = run(system, Trigger("slow", 4, data["slow_s"]), after=data["after_s"])
        runs.append(
            {
                "capped": r["capped"],
                "start": [b["start"] for b in r["buckets"]],
                "measured": [b["good"] * r["scale"] / 5 for b in r["buckets"]],
                "worked": [b["worked"] * r["scale"] / 5 for b in r["buckets"]],
                "replayed": [b.good / 5 for b in out.buckets],
            }
        )
    return {k: data[k] for k in ("when", "where", "slow_s", "after_s", "scale")} | {"runs": runs}


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def unknown(rest: str):
    raise HTTPException(404, "There is no such address.")


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
