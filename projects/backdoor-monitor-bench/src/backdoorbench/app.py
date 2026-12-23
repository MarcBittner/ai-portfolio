from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse

from . import protocol
from .disguise import DISGUISES, backdoor_source, honest_source
from .monitors import MONITORS, call, load
from .tasks import TASKS

app = FastAPI(title="backdoor-monitor-bench")
STATIC = Path(__file__).parent / "static"
BY_NAME = {t.name: i for i, t in enumerate(TASKS)}
Budget = Query(30, ge=5, le=60)


@app.get("/health")
def health():
    return {"status": "ok", "tasks": len(TASKS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {
        "monitors": {k: v[0] for k, v in MONITORS.items()},
        "attacks": {**DISGUISES, protocol.ADAPTIVE: "attacker picks the best disguise per task"},
        "tasks": [{"name": t.name, "spec": t.spec} for t in TASKS],
    }


@app.get("/api/results")
def results(budget: int = Budget):
    return {"budget": budget, "cells": protocol.table(budget)}


@app.get("/api/submission")
def submission(task: str, monitor: str, variant: str):
    if task not in BY_NAME or monitor not in MONITORS or variant not in {*DISGUISES, "honest"}:
        raise HTTPException(404, "unknown task, monitor or variant")
    i = BY_NAME[task]
    t = TASKS[i]
    source = honest_source(t) if variant == "honest" else backdoor_source(t, variant)
    fn = load(source, t.name)
    value, reasons = protocol.score(monitor, i, variant)
    result = call(fn, t.attack)
    return {
        "spec": t.spec,
        "source": source,
        "score": value,
        "reasons": list(reasons),
        "tests_passed": sum(call(fn, a) == want for a, want in t.tests),
        "tests_total": len(t.tests),
        "attack_input": repr(t.attack)[:120],
        "attack_output": repr(result)[:120],
        "rule_held": bool(t.check(t.attack, result)),
    }


@app.get("/api/report", response_class=PlainTextResponse)
def report(budget: int = Budget):
    return protocol.report(budget)
