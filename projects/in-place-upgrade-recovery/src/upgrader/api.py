import threading
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db, engine, preflight, rules, runner, seed

app = FastAPI(title="In-place upgrade recovery")

# Visitors share one set of data, so their requests take turns. The worker is a separate process.
turn = threading.Lock()

NAMES = {"north": "Hospital group North", "east": "Clinic network East"}
Action = Literal["run", "kill", "cut-over", "rebuild", "roll-back", "load"]


def state(env: str) -> dict:
    with db.connect() as c:
        c.autocommit = True
        up = engine.upgrade_row(c, env)
        serving = c.execute(f"SELECT release FROM {env}_app.install").fetchone()["release"]
        patients = c.execute(f"SELECT count(*) AS n FROM {env}_data.patient").fetchone()["n"]
        report, _ = seed.CUSTOMER_REPORT[env]
        listed = c.execute(f"SELECT count(*) AS n FROM {report}").fetchone()["n"]
        total = engine.batches(c, env, up["batch_size"]) if up else 0
        done = up and up["batches_done"]
        built = past = 0
        if up:
            counts = c.execute(f"SELECT count(*) AS built, count(*) FILTER (WHERE patient_id > %s) AS past "
                               f"FROM {engine.score_table(env, engine.NEW)}", (done * up["batch_size"],)).fetchone()
            built, past = counts["built"], counts["past"]
        checks = preflight.check(c, env)
        phase = rules.phase(bool(runner.holders(c, env)), serving, done, total)
        finding = up and up["finding"]
        return {
            "id": env, "name": NAMES[env], "from": engine.OLD, "to": engine.NEW, "phase": phase, "serving": serving,
            "patients": patients, "report": report, "report_rows": listed, "batches": total, "batches_done": done or 0,
            "completed": bool(up and up["completed"]),
            "batch_size": up and up["batch_size"], "built": built, "rows_past_checkpoint": past, "checks": checks,
            "finding": finding, "error": up and up["error"],
            "next": rules.next_move(phase, finding, [k for k in checks if not k["ok"]], done),
            "log": c.execute(f"SELECT at, who, what FROM {env}_app.upgrade_log ORDER BY id DESC LIMIT 12").fetchall(),
        }


def known(env: str) -> None:
    if env not in engine.ENVIRONMENTS:
        raise HTTPException(404, "No such environment")


@app.exception_handler(engine.Refused)
def refused(_: Request, error: engine.Refused) -> JSONResponse:
    return JSONResponse({"message": str(error)}, status_code=409)


@app.exception_handler(psycopg.OperationalError)
def database_away(_: Request, error: psycopg.OperationalError) -> JSONResponse:
    return JSONResponse({"message": "The customer's database did not answer. What was saved before stays saved."}, status_code=424)


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/environments")
def environments() -> list[dict]:
    with turn:
        return [{k: s[k] for k in ("id", "name", "phase", "patients", "batches", "batches_done", "serving", "next")}
                for s in map(state, engine.ENVIRONMENTS)]


@app.get("/api/environments/{env}")
def environment(env: str) -> dict:
    known(env)
    with turn:
        return state(env)


@app.post("/api/environments/{env}/fix/{check}")
def fix(env: str, check: Literal["read", "create", "views"]) -> dict:
    known(env)
    with turn:
        with db.connect() as c:
            if not preflight.apply_fix(c, env, check):
                raise engine.Refused("That check already passes.")
        return state(env)


@app.post("/api/environments/{env}/{action}")
def act(env: str, action: Action) -> dict:
    known(env)
    with turn:
        if action == "run":
            runner.run(env)
        elif action == "kill":
            if not runner.stop(env):
                raise engine.Refused("No worker is running.")
            with db.product(env) as c:
                up = engine.upgrade_row(c, env)
                if up["batches_done"] < engine.batches(c, env, up["batch_size"]):
                    engine.log(c, env, "worker", f"Killed during batch {up['batches_done'] + 1}. "
                                                 "The open batch was rolled back.")
        elif action == "load":
            engine.land_load(env)
        else:
            step = {"cut-over": engine.cut_over, "rebuild": engine.rebuild_changed, "roll-back": engine.roll_back}
            with db.product(env) as c:
                step[action](c, env)
        return state(env)


@app.post("/api/reset")
def reset() -> dict:
    with turn:
        runner.stop_all()
        seed.reset()
    return {"status": "reset"}


app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True), name="web")
