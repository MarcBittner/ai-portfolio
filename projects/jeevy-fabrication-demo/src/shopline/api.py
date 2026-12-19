from __future__ import annotations

import asyncio
import contextlib
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from shopline import (
    config,
    contract,
    db,
    features,
    ingest,
    line,
    perf,
    registry,
    seed,
    selfcheck,
    sim,
)

STATIC = Path(__file__).parent / "static"
STARTED = time.time()


def _reaper() -> None:
    while True:
        time.sleep(300)
        with contextlib.suppress(Exception):
            line.reap()


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_schema()
    seed.seed_if_empty()
    line.reap()
    registry.station_baseline()
    if os.environ.get("SHOPLINE_REAPER", "1") == "1":
        threading.Thread(target=_reaper, daemon=True).start()
    yield
    db.close()


app = FastAPI(title="Jeevy shop-floor data line demo", lifespan=lifespan)


def session(request: Request, response: Response) -> tuple[str, dict]:
    sid = request.cookies.get("sid")
    sess = line.touch(sid) if sid else None
    if sess is None:
        sid = line.new_session()
        sess = line.touch(sid)
        response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=config.SESSION_TTL_MIN * 60)
    return sid, sess


class Toggle(BaseModel):
    name: str
    on: bool


class RunBody(BaseModel):
    seconds: int = Field(60, ge=5, le=120)


class TrainBody(BaseModel):
    dataset_id: int
    split: str = "by_job"
    groups: list[str] = ["gas", "heat", "arc"]
    l2: float = Field(1.0, ge=0, le=100)


class PerfBody(BaseModel):
    query: str


class IndexBody(BaseModel):
    action: str


@app.get("/health")
def health():
    return {"ok": True, "uptime_s": int(time.time() - STARTED)}


@app.get("/api/state")
def state(request: Request, response: Response):
    sid, sess = session(request, response)
    return {
        "sid": sid, "faults": sess["faults"], "adapters": sess["adapters"], "running": sess["sim_running"],
        "scenarios": sim.SCENARIOS, "features": config.FEATURES, "groups": config.FEATURE_GROUPS,
        "champion": (lambda c: {"id": c["id"], "name": f"logit-r{c['id']}"} if c else {"id": 0, "name": "rules-v0"})(
            registry.champion(sid)),
        "history": db.one("SELECT (SELECT count(*) FROM samples) AS samples, (SELECT count(*) FROM joints) AS joints, "
                          "(SELECT count(*) FROM jobs) AS jobs, (SELECT count(*) FROM inspections) AS inspected"),
    }


@app.post("/api/reset")
def reset(request: Request, response: Response):
    sid, _ = session(request, response)
    line.reset(sid)
    db.q("DELETE FROM runs WHERE sid=%s", (sid,))
    return {"ok": True}


@app.post("/api/faults")
def faults(body: Toggle, request: Request, response: Response):
    sid, _ = session(request, response)
    if body.name not in sim.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    db.q("UPDATE sessions SET faults = CASE WHEN %s THEN faults || jsonb_build_object(%s::text, true) "
         "ELSE faults - %s END WHERE sid=%s", (body.on, body.name, body.name, sid))
    with db.conn() as c:
        ingest.audit(c, sid, "fault", f"{'enabled' if body.on else 'cleared'}: {sim.SCENARIOS[body.name]['title']}")
    return {"ok": True}


@app.post("/api/adapters")
def adapters(body: Toggle, request: Request, response: Response):
    sid, _ = session(request, response)
    if body.name != contract.ADAPTER_GAS:
        raise HTTPException(404, "unknown adapter")
    db.q("UPDATE sessions SET adapters = CASE WHEN %s THEN '[\"gas_cfh_to_lpm\"]'::jsonb ELSE '[]'::jsonb END "
         "WHERE sid=%s", (body.on, sid))
    with db.conn() as c:
        ingest.audit(c, sid, "adapter", f"{'registered' if body.on else 'removed'} adapter {contract.ADAPTER_GAS}")
    return {"ok": True}


@app.post("/api/sim/run")
async def sim_run(body: RunBody, request: Request, response: Response):
    sid, sess = session(request, response)
    got = db.q("UPDATE sessions SET sim_running=true WHERE sid=%s AND NOT sim_running RETURNING sid", (sid,))
    if not got:
        raise HTTPException(409, "a run is already in progress")
    asyncio.create_task(sim.run(sid, app, body.seconds))
    return {"started": True, "ticks": max(1, body.seconds // sim.TICK_S)}


@app.post("/api/ingest/{sid}")
def ingest_route(sid: str, payload: dict):
    try:
        return ingest.ingest(sid, payload)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/line")
def line_state(request: Request, response: Response):
    sid, sess = session(request, response)
    dead = db.q("SELECT id, device_id, seq, code, reason, status FROM dead_letter WHERE sid=%s "
                "ORDER BY id DESC LIMIT 5", (sid,))
    counts = db.one("SELECT count(*) FILTER (WHERE status='open') AS open, count(*) FILTER (WHERE status='replayed') "
                    "AS replayed FROM dead_letter WHERE sid=%s", (sid,))
    total = db.one("SELECT count(*) AS n FROM live_samples WHERE sid=%s", (sid,))["n"]
    return {
        "running": sess["sim_running"], "progress": sim.RUNNING.get(sid), "stored": total,
        "sim_now": sess["sim_now"].isoformat(), "devices": line.devices(sid, sess),
        "dead_letters": dead, "dead_counts": counts,
        "audit": db.q("SELECT ts, kind, detail FROM audit WHERE sid=%s ORDER BY id DESC LIMIT 12", (sid,)),
        "adapters": sess["adapters"], "faults": sess["faults"],
    }


@app.post("/api/deadletter/replay")
def replay(request: Request, response: Response):
    sid, _ = session(request, response)
    return ingest.replay_dead_letters(sid)


@app.get("/api/perf")
def perf_info():
    return {"queries": {k: {kk: vv for kk, vv in v.items()} for k, v in perf.QUERIES.items()},
            "indexed": perf.indexes_present(), "sizes": perf.sizes()}


@app.post("/api/perf/run")
def perf_run(body: PerfBody):
    if body.query not in perf.QUERIES:
        raise HTTPException(404, "unknown query")
    return {"naive": perf.explain(body.query, "samples_naive"), "tuned": perf.explain(body.query, "samples"),
            "indexed": perf.indexes_present(), "sql": perf.QUERIES[body.query]["sql"].format(t="samples_naive")}


@app.post("/api/perf/indexes")
def perf_indexes(body: IndexBody):
    try:
        return perf.set_indexes(body.action)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/dataset/build")
def dataset_build(request: Request, response: Response):
    sid, _ = session(request, response)
    return registry.build_dataset(sid)


@app.get("/api/models")
def models(request: Request, response: Response):
    sid, _ = session(request, response)
    return {"datasets": registry.list_datasets(sid), "runs": registry.list_runs(sid),
            "feature_sql": features.HISTORY_SQL}


@app.post("/api/train")
def train(body: TrainBody, request: Request, response: Response):
    sid, _ = session(request, response)
    try:
        return registry.train(sid, body.dataset_id, body.split, body.groups, body.l2)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/promote/{run_id}")
def promote(run_id: int, request: Request, response: Response):
    sid, _ = session(request, response)
    try:
        return registry.promote(sid, run_id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except PermissionError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/joints")
def joints(request: Request, response: Response):
    sid, _ = session(request, response)
    return registry.sample_joints(sid)


@app.get("/api/score/{joint_id}")
def score(joint_id: str, request: Request, response: Response):
    sid, _ = session(request, response)
    try:
        return registry.score_joint(sid, joint_id)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


@app.get("/api/live/scores")
def live_scores(request: Request, response: Response):
    sid, _ = session(request, response)
    sess = line.touch(sid)
    z = {d["device"]: d["gas_z"] for d in line.devices(sid, sess)}
    return [{**r, "gas_z": z.get(r["device"])} for r in registry.live_scores(sid)]


@app.get("/api/selfcheck")
def self_check():
    return selfcheck.run()


app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
