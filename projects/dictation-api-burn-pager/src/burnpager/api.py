from __future__ import annotations

import os
import shutil
import subprocess
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import evaluate, llm, ops, sim, slo
from .investigate import investigate

STATIC = Path(__file__).parent / "static"


def start_prometheus() -> subprocess.Popen | None:
    seed = os.environ.get("TSDB_SEED")
    if not seed or not shutil.which("prometheus"):
        return None
    data = Path("/tmp/tsdb")
    shutil.rmtree(data, ignore_errors=True)
    shutil.copytree(seed, data)
    Path("/tmp/prometheus.yml").write_text("global: {}\n")
    proc = subprocess.Popen(["prometheus", "--config.file=/tmp/prometheus.yml", f"--storage.tsdb.path={data}",
                             "--storage.tsdb.retention.time=100y", "--web.listen-address=127.0.0.1:9090", "--log.level=warn"])
    for _ in range(100):
        if slo.Prometheus().ready():
            break
        time.sleep(0.2)
    return proc


@asynccontextmanager
async def lifespan(_: FastAPI):
    proc = start_prometheus()
    yield
    if proc:
        proc.terminate()


app = FastAPI(title="Dictation API burn-rate pager", lifespan=lifespan)


class Case(BaseModel):
    scenario: str
    objective: float | None = None


class Decide(Case):
    action: str


class Book(Case):
    action: str | None = None


def case(body: Case) -> tuple[sim.Scenario, object, dict]:
    sc = sim.SCENARIOS.get(body.scenario)
    if not sc:
        raise HTTPException(404, "no such scenario")
    if body.objective is not None and body.objective not in slo.CHOICES:
        raise HTTPException(422, "objective must be one of " + ", ".join(map(str, slo.CHOICES)))
    eng = slo.engine()
    return sc, eng, slo.evaluate(eng, sc.key, sc.service, sim.NOW, body.objective)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()


@app.get("/health")
def health():
    return {"ok": True, "engine": "prometheus" if slo.Prometheus().ready() else "builtin", "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return [{"key": s.key, "title": s.title, "blurb": s.blurb, "service": s.service, "objective": slo.OBJECTIVES[s.service]}
            for s in sim.SCENARIOS.values()]


@app.post("/api/open")
def open_case(body: Case):
    sc, eng, mine = case(body)
    board = [mine if n == sc.service else slo.evaluate(eng, sc.key, n) for n in sim.SERVICES]
    spark = [round(eng.ratio(sc.key, sc.service, m, 5) / (1 - mine["objective"]), 2) for m in range(sim.NOW - 90, sim.NOW + 1, 2)]
    firing = next((p for a, p in zip(mine["alerts"], slo.POLICIES, strict=True) if a["firing"]), slo.POLICIES[0])
    expr = slo.alert_expr(f'scenario="{sc.key}",service="{sc.service}"', mine["objective"], *firing[1:])
    return {"service": sc.service, "engine": eng.name, "board": board, "mine": mine, "spark": spark, "promql": expr,
            "evidence": [{"id": i, "kind": k, "text": t} for i, k, t in sc.evidence],
            "actions": [{"key": k, "text": v} for k, v in ops.ACTIONS.items()]}


@app.post("/api/investigate")
def run_investigation(body: Case, request: Request):
    sc, _, mine = case(body)
    return investigate(sc, mine, visitor=visitor(request))


@app.post("/api/act")
def act(body: Decide):
    sc, eng, mine = case(body)
    allowed, why = ops.gate(body.action, ops_cause(sc, mine))
    if not allowed:
        return {"allowed": False, "why": why}
    return {"allowed": True, "why": why, "outcome": ops.execute(eng, sc, body.action, mine["objective"])}


@app.post("/api/runbook")
def write_runbook(body: Book, request: Request):
    sc, _, mine = case(body)
    return ops.runbook(sc, ops_cause(sc, mine), body.action, visitor=visitor(request))


def ops_cause(sc: sim.Scenario, mine: dict) -> str:
    return evaluate.rules(sc, mine["decision"])


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


@app.get("/api/rules.yaml", response_class=PlainTextResponse)
def rules_yaml():
    return slo.rules_yaml()
