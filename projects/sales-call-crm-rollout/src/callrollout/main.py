import os
import threading
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import bench, gateway, plan, rules, trial

FieldName = Literal["fleet_size", "current_provider", "contract_end", "next_meeting", "decision_maker", "main_need"]
Option = Literal["hand", "rules", "rules+small", "small", "rules+large", "large", "small+large", "rules+small+large",
                 "rules+run", "run"]
MAX_BODY = 1_000_000
# Fleet size sets price and territory, so it starts stricter than the rest.
LIMITS = {**dict.fromkeys(rules.FIELDS, 10.0), "fleet_size": 5.0}
solving = threading.Lock()

app = FastAPI(title="Sales call to CRM rollout", docs_url=None, redoc_url=None, openapi_url=None)


class Run(BaseModel):
    csv: str = Field(max_length=bench.RUN_LIMIT)


class PlanIn(BaseModel):
    settings: plan.Settings = Field(default_factory=plan.Settings)
    limits: dict[FieldName, Annotated[float, Field(ge=0, le=100)]] = {}
    pins: dict[FieldName, Option] = {}
    run: Run | None = None


class TryIn(BaseModel):
    text: str = Field(max_length=12_000)
    date: date
    routes: dict[FieldName, Option] = {}
    modes: dict[FieldName, Literal["hand", "auto", "confirm"]] = {}


def refuse(message: str, status: int = 422) -> JSONResponse:
    return JSONResponse({"detail": message}, status)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    if first["loc"][-1] == "date":
        return refuse("Choose the day of the call.")
    name = next((str(x) for x in reversed(first["loc"]) if isinstance(x, str)), "input")
    message = first["msg"].replace("Input should be", "must be").rstrip(".")
    message = message.replace("greater than or equal to", "at least").replace("less than or equal to", "at most")
    if first["type"].startswith("int_"):
        message = "must be a whole number"
    return refuse(f"{name.replace('_', ' ').capitalize()} {message}." if message.startswith("must") else
                  f"{name.replace('_', ' ').capitalize()}: {message}.")


@app.exception_handler(bench.BadRun)
async def bad_run(_: Request, e: bench.BadRun) -> JSONResponse:
    return refuse(f"The run was not added. {e}")


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = 0
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return refuse("That is more than this page accepts.", 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    answer = await call_next(request)
    answer.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        answer.headers["Cache-Control"] = "private, no-store"
    return answer


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"fields": rules.FIELDS, "calls": list(bench.calls().values()),
            "answers": {k: v["answers"] for k, v in bench.sources().items() if k != "hand"},
            "defaults": {"settings": plan.Settings().model_dump(), "limits": LIMITS},
            "model": gateway.ready()}


@app.get("/api/example-run")
def example_run():
    return {"csv": (bench.DATA / "example_run.csv").read_text(encoding="utf8")}


@app.post("/api/plan")
def make_plan(body: PlanIn):
    limits = {**LIMITS, **body.limits}
    sources = {k: v["states"] for k, v in bench.sources().items()}
    added = None
    if body.run:
        added = bench.parse_run(body.run.csv)
        sources["run"] = added["states"]
    elif any("run" in p for p in body.pins.values()):
        return refuse("That field is pinned to an added run, but no run is added.")
    with solving:
        out = plan.solve(sources, body.settings, limits, dict(body.pins))
    out["run"] = added and {k: added[k] for k in ("answers", "stopped", "missing", "quotes")}
    return out


@app.post("/api/try")
def try_call(body: TryIn):
    if not body.text.strip():
        return refuse("Paste a call first. Start each line with Rep: or Buyer:.")
    routes = {f: body.routes.get(f, "rules") for f in rules.FIELDS}
    return trial.run(body.text, body.date, routes, dict(body.modes))


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
