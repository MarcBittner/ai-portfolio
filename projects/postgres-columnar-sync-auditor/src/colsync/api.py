from __future__ import annotations

import itertools
import os
import shutil
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ask as asking
from . import diagnose as dx
from .evaluate import evaluate
from .pg import Cluster
from .pipeline import SCENARIOS, Run

ROOT = Path(os.environ.get("PGROOT", "/tmp/colsync"))
STATIC = Path(__file__).parent / "static"
# One Postgres, one replication slot: runs are serialised.
LOCK = threading.Lock()
STATE: dict = {"ids": itertools.count(1)}


@asynccontextmanager
async def lifespan(app: FastAPI):
    cluster = Cluster(ROOT)
    cluster.start()
    shutil.rmtree(ROOT / "wh", ignore_errors=True)
    STATE.update(cluster=cluster, run=None)
    STATE["eval"] = evaluate(cluster, ROOT / "wh")
    yield
    cluster.stop()


app = FastAPI(title="postgres-columnar-sync-auditor", lifespan=lifespan)


class RunIn(BaseModel):
    scenario: str


class RunRef(BaseModel):
    run_id: int


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=200)
    sql: str | None = Field(default=None, max_length=500)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "local"


def current(run_id: int) -> Run:
    run = STATE["run"]
    if run is None or run.id != run_id:
        raise HTTPException(409, "A newer run replaced this one. Run the scenario again.")
    return run


def start(scenario: str) -> dict:
    shutil.rmtree(ROOT / "wh", ignore_errors=True)
    run = Run(STATE["cluster"], ROOT / "wh", scenario, next(STATE["ids"]))
    out = run.execute()
    STATE["run"] = run
    return out


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "eval_passed": STATE["eval"]["passed"]}


@app.get("/api/config")
def config():
    return {"scenarios": {k: v[0] for k, v in SCENARIOS.items()},
            "questions": list(asking.SAMPLES)}


@app.get("/api/eval")
def eval_table():
    return STATE["eval"]


@app.post("/api/run")
def run_scenario(body: RunIn):
    if body.scenario not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    with LOCK:
        return start(body.scenario)


@app.post("/api/diagnose")
def diagnose(body: RunRef, request: Request):
    run = current(body.run_id)
    return dx.diagnose(run.report, run.items, visitor(request))


@app.post("/api/review")
def review(body: RunRef, request: Request):
    run = current(body.run_id)
    cause = dx.verdict(run.report)
    if cause == "healthy":
        raise HTTPException(400, "Nothing broke in this run, so there is no incident to review.")
    return dx.review(cause, run.report, run.items, visitor(request))


@app.post("/api/repair")
def repair(body: RunRef):
    with LOCK:
        run = current(body.run_id)
        if run.report["clean"]:
            raise HTTPException(400, "The warehouse already matches Postgres.")
        return run.repair()


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    with LOCK:
        if STATE["run"] is None:
            start("healthy")
        run = STATE["run"]
    columns = list(run.loader.columns)
    try:
        written = ({"sql": body.sql, "source": "typed by you"} if body.sql
                   else asking.write_sql(body.question, columns, visitor(request)))
        sql = asking.guard(written["sql"], columns)
    except asking.Refused as exc:
        return {"refused": str(exc), **(written if "written" in locals() else {})}
    with LOCK:
        con = run.loader.connect()
        try:
            cur = con.execute(sql)
            names = [d[0] for d in cur.description]
            rows = cur.fetchmany(50)
        except Exception as exc:
            return {**written, "refused": f"the warehouse rejected it: {str(exc)[:160]}"}
        finally:
            con.close()
        with run.cluster.connect() as pg:
            pg.execute("SET default_transaction_read_only = on")
            pg.execute("SET statement_timeout = '3s'")
            try:
                source = [tuple(r.values()) for r in pg.execute(sql).fetchmany(50)]
            except Exception as exc:
                return {**written, "refused": f"Postgres rejected it: {str(exc)[:160]}"}
        sizes = run.loader.column_bytes()
    used = asking.referenced(sql, columns)
    return {**written, "sql": sql, "columns": names, "rows": rows,
            "matches_postgres": asking.normalise(rows) == asking.normalise(source),
            "scan": {"columns_read": used, "bytes_read": sum(sizes.get(c, 0) for c in used),
                     "bytes_total": sum(sizes.values())},
            "run": SCENARIOS[run.scenario][0]}
