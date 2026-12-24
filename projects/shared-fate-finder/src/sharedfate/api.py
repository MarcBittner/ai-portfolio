import asyncio
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field, ValidationError

from . import upload
from .check import check
from .fate import predict
from .lab.control import AREAS, POOL, PROCESSES, Busy, Lab
from .lab.memory import children, proportional_mb
from .plan import Inputs, search
from .sample.source import ROOT, example, sample_files, sample_traffic
from .scan.report import scan

log = logging.getLogger("sharedfate")
MAX_BODY = 8_000_000
READ_WITHIN = 14
LAB_DB_LIMIT = 50
READING = asyncio.Semaphore(1)


def _plain_name(name: str) -> str:
    return "".join(c for c in name if c.isalnum() or c in " -")[:24].strip() or "A visitor"


Visitor = Annotated[str, AfterValidator(_plain_name)]
Area = Literal["signin", "therapists", "appointments", "notes", "claims", "payouts"]


class Order(BaseModel):
    by: Visitor = "A visitor"


class BreakOrder(Order):
    area: Area


class MigrationOrder(Order):
    limited: bool = False


class CutOrder(Order):
    plan: int = Field(0, ge=0, le=2)
    unhealthy: bool = False


class RushOrder(Order):
    area: Area = "payouts"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.lab = lab = Lab(os.environ.get("DATABASE_URL", "postgresql://app@/postgres?host=/tmp"))
    await lab.start()
    yield
    await lab.close()


app = FastAPI(title="shared-fate-finder", lifespan=lifespan)
SAMPLE = scan(sample_files())
FATE = predict(SAMPLE, sample_traffic())
FATE["areas"] = list(AREAS)
SAMPLE_CHECK = check(sample_files(), (ROOT / "traffic.csv").read_text(), PROCESSES, POOL, LAB_DB_LIMIT)


def lab_plan(lab: Lab) -> dict:
    """The plan for the running sample. A measured row replaces the row that was read from the code."""
    inputs = Inputs.from_fate(FATE, processes=PROCESSES, pool=POOL, db_limit=LAB_DB_LIMIT)
    measured = []
    for area, row in lab.grids["one"].items():
        if any(box["share"] is None for box in row["boxes"].values()):
            continue
        measured.append(area)
        for other, box in row["boxes"].items():
            inputs.harm[area][other] = round(1 - box["share"], 3)
            inputs.stays[area][other] = min(inputs.stays[area][other], inputs.harm[area][other])
    return {**search(inputs), "measured_rows": measured}


@app.get("/health")
async def health(request: Request):
    return {"status": "ok", "lab": request.app.state.lab.status}


@app.get("/api/state")
async def state(request: Request):
    return request.app.state.lab.state()


@app.get("/api/sample")
async def sample():
    return {"check": SAMPLE_CHECK, "example": example(), "processes": PROCESSES, "pool": POOL,
            "files": {f.file: sample_files()[f.file] for f in SAMPLE.findings}}


@app.get("/api/plan")
async def plan(request: Request):
    return lab_plan(request.app.state.lab)


def _start(run) -> dict:
    try:
        run()
    except Busy as busy:
        raise HTTPException(409, str(busy)) from busy
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"started": True}


@app.post("/api/break")
async def break_area(order: BreakOrder, request: Request):
    return _start(lambda: request.app.state.lab.break_area(order.area, order.by))


@app.post("/api/grid")
async def grid(order: Order, request: Request):
    return _start(lambda: request.app.state.lab.measure_grid(order.by))


@app.post("/api/cut")
async def cut(order: CutOrder, request: Request):
    lab = request.app.state.lab
    plans = lab_plan(lab)["plans"]
    if order.plan >= len(plans):
        raise HTTPException(422, "there is no such plan")
    return _start(lambda: lab.cut(plans[order.plan]["slices"], order.by, healthy=not order.unhealthy))


@app.post("/api/put-back")
async def put_back(order: Order, request: Request):
    return _start(lambda: request.app.state.lab.put_back(order.by))


@app.post("/api/migration")
async def migration(order: MigrationOrder, request: Request):
    return _start(lambda: request.app.state.lab.run_migration(order.limited, order.by))


@app.post("/api/rush")
async def rush(order: RushOrder, request: Request):
    lab = request.app.state.lab
    return _start(lambda: lab.measure_cost(order.area, lab_plan(lab)["plans"][0]["slices"], order.by))


@app.post("/api/reset")
async def reset(order: Order, request: Request):
    return _start(lambda: request.app.state.lab.reset(order.by))


class SentFile(BaseModel):
    name: str = Field(max_length=300)
    text: str


class ScanOrder(BaseModel):
    files: list[SentFile] = Field([], max_length=200)
    zip: str = ""
    traffic: str = Field("", max_length=200_000)
    processes: int = Field(4, ge=1, le=40)
    pool: int = Field(5, ge=1, le=100)
    db_limit: int = Field(100, ge=1, le=10_000)


WRONG = {
    "processes": "Processes must be a whole number from 1 to 40.",
    "pool": "Connections per process must be a whole number from 1 to 100.",
    "db_limit": "Connection limit of the database must be a whole number from 1 to 10000.",
    "traffic": "The CSV is too long. Send at most 200 KB.",
}


@app.post("/api/scan")
async def read_code(request: Request):
    """The code goes to a process of its own, through a pipe. This process never parses it."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "That is more than this page reads. Send at most 5 MB as a zip.")
    try:
        order = ScanOrder.model_validate_json(body)
    except ValidationError as error:
        field = str((error.errors()[0]["loc"] or ("",))[0])
        raise HTTPException(422, WRONG.get(field, "The request does not have the expected form.")) from error
    async with READING:
        child = await asyncio.create_subprocess_exec(
            sys.executable, "-I", upload.__file__, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, env={}, cwd="/")
        try:
            out, _ = await asyncio.wait_for(child.communicate(order.model_dump_json().encode()), READ_WITHIN)
        except TimeoutError:
            raise HTTPException(422, "Reading took too long and was stopped.") from None
        finally:
            if child.returncode is None:
                child.kill()
                await child.wait()
    if child.returncode or not out:
        raise HTTPException(422, "Reading these files went over the limit of time or memory and was stopped.")
    answer = json.loads(out)
    if "error" in answer:
        raise HTTPException(422, answer["error"])
    return answer


@app.get("/metrics", response_class=PlainTextResponse)
async def metrics(request: Request):
    lab = request.app.state.lab
    lines = []

    def metric(name: str, kind: str, about: str, rows: list[tuple[str, float]]) -> None:
        lines.extend([f"# HELP sharedfate_{name} {about}", f"# TYPE sharedfate_{name} {kind}"])
        lines.extend(f"sharedfate_{name}{labels} {value}" for labels, value in rows)

    if lab.status == "ready":
        total = await lab.totals()
        for index, (name, about) in enumerate([
                ("requests_total", "Requests that were due, by route."),
                ("requests_in_time_total", "Requests answered with success within one second of being due."),
                ("requests_failed_total", "Requests answered with an error or not at all.")]):
            metric(name, "counter", about, [
                (f'{{route="{route}"}}', row[index]) for route, row in total["routes"].items()])
        metric("requests_waiting", "gauge", "Requests without an answer yet.", [("", total["waiting"])])
        metric("load_lag_seconds", "gauge", "How late the load generator itself sends.", [("", total["lag"])])
    gauges = [(f'{{worker="{w.name}"}}', w.gauge) for w in lab.workers.values() if w.gauge]
    for name, key, about in [("event_loop_blocked_seconds", "loop_blocked", "Time since the event loop last ran."),
                             ("threads_in_use", "threads", "Threads of the shared pool in use."),
                             ("threads_limit", "threads_max", "Size of the thread pool."),
                             ("db_connections_in_use", "connections", "Pooled connections in use."),
                             ("db_connections_limit", "connections_max", "Size of the database pool.")]:
        metric(name, "gauge", about, [(labels, g[key]) for labels, g in gauges])
    metric("slices", "gauge", "Slices the paths are split into.", [("", max(1, len(lab.slices)))])
    metric("process_restarts_total", "counter", "Processes started again after they died.", [("", lab.restarts)])
    memory = await asyncio.to_thread(lambda: proportional_mb(children(os.getpid())))
    metric("memory_megabytes", "gauge", "Proportional set size of all processes except the database.",
           [("", round(memory, 1))])
    return "\n".join(lines) + "\n"


def with_page(app: FastAPI, web: Path) -> FastAPI:
    app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    async def page():
        return FileResponse(web / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/{path:path}", include_in_schema=False)
    async def anywhere_else(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "there is nothing at this address")
        return RedirectResponse("/")

    return app


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if WEB.is_dir():
    with_page(app, WEB)
