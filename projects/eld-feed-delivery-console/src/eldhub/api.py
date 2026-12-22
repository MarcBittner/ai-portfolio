from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import adapters, db, delivery, pipeline, sim

app = FastAPI(title="ELD feed delivery console")
PAGE = Path(__file__).with_name("static") / "index.html"

LATENCY_TARGET_S = 5
SUCCESS_TARGET = 0.999


class Spec(BaseModel):
    spec: dict


class Mode(BaseModel):
    mode: Literal["healthy", "failing"]


@app.exception_handler(adapters.BadSpec)
def bad_spec(_: Request, ex: adapters.BadSpec):
    return JSONResponse({"detail": str(ex)}, status_code=422)


def one(conn, table: str, key: str, value: str) -> dict:
    row = conn.execute(f"SELECT * FROM {table} WHERE {key}=%s", (value,)).fetchone()
    if not row:
        raise HTTPException(404, f"unknown {value}")
    return row


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"ok": True}


@app.post("/api/reset")
def reset():
    db.reset()
    return {"ok": True}


@app.post("/api/webhooks/{provider}", status_code=202)
def webhook(provider: str, payload: dict):
    """What an ELD provider calls. Accepting is separate from processing, so a slow or broken adapter loses nothing."""
    with db.connect() as c:
        one(c, "adapters", "provider", provider)
        try:
            return pipeline.accept(c, [(provider, payload)])
        except pipeline.Full as ex:
            raise HTTPException(429, str(ex)) from None


@app.post("/api/burst", status_code=202)
def burst():
    with db.connect() as c:
        try:
            return pipeline.accept(c, sim.burst())
        except pipeline.Full as ex:
            raise HTTPException(429, str(ex)) from None


@app.post("/api/crash-worker")
def crash_worker():
    """Accept a burst, then kill the worker halfway through its batch and show the database rolled it back."""
    pipeline.pause(2.5)
    with db.connect() as c:
        try:
            pipeline.accept(c, sim.burst(200))
        except pipeline.Full as ex:
            raise HTTPException(429, str(ex)) from None
    count = "SELECT count(*) FILTER (WHERE status='queued') AS queued FROM events"
    with db.connect() as c:
        before = c.execute(count).fetchone()["queued"]
    message = None
    try:
        with db.connect() as c:
            pipeline.normalize_batch(c, 200, crash=True)
    except pipeline.WorkerCrash as ex:
        message = str(ex)
    with db.connect() as c:
        after = c.execute(count).fetchone()["queued"]
    return {"error": message, "queued_before": before, "queued_after": after}


@app.get("/api/adapters/{provider}")
def adapter(provider: str):
    with db.connect() as c:
        return one(c, "adapters", "provider", provider)


@app.post("/api/adapters/NorthAxle/test")
def test_adapter(body: Spec):
    results = pipeline.contract_test(body.spec, sim.samples())
    return {"passed": sum(r["ok"] for r in results), "total": len(results), "results": results}


@app.post("/api/adapters/NorthAxle/publish")
def publish(body: Spec):
    results = pipeline.contract_test(body.spec, sim.samples())
    failed = [r["error"] for r in results if not r["ok"]]
    if failed:
        raise HTTPException(409, f"{len(failed)} of {len(results)} sample payloads fail: {failed[0]}")
    with db.connect() as c:
        replayed = pipeline.publish(c, "NorthAxle", body.spec)
    return {"replayed": replayed}


@app.post("/api/subscribers/{name}/mode")
def set_mode(name: str, body: Mode):
    with db.connect() as c:
        one(c, "subscribers", "name", name)
        c.execute("UPDATE subscribers SET mode=%s WHERE name=%s", (body.mode, name))
    return {"ok": True}


@app.post("/api/subscribers/{name}/replay")
def replay(name: str):
    with db.connect() as c:
        one(c, "subscribers", "name", name)
        return {"replayed": delivery.replay_dead(c, name)}


@app.get("/api/status")
def status():
    with db.connect() as c:
        ledger = c.execute(
            "SELECT count(*) AS stored, count(*) FILTER (WHERE status='normalized') AS normalized, "
            "count(*) FILTER (WHERE status='queued') AS queued, count(*) FILTER (WHERE status='held') AS held "
            "FROM events").fetchone()
        providers = c.execute(
            "SELECT a.provider, a.published, a.version, count(e.id) AS stored, "
            "count(e.id) FILTER (WHERE e.status='held') AS held "
            "FROM adapters a LEFT JOIN events e USING (provider) GROUP BY a.provider ORDER BY a.provider").fetchall()
        held = c.execute("SELECT provider, reason, count(*) AS n FROM events WHERE status='held' "
                         "GROUP BY provider, reason ORDER BY n DESC LIMIT 6").fetchall()
        vehicles = c.execute(
            "SELECT DISTINCT ON (carrier, vehicle) carrier, vehicle, provider, recorded_at, lat, lon, speed_mph, "
            "odometer_miles, duty_status FROM readings ORDER BY carrier, vehicle, recorded_at DESC").fetchall()
        subscribers = c.execute(
            "SELECT s.name, s.kind, s.mode, s.consented, "
            "count(d.id) FILTER (WHERE d.status='delivered') AS delivered, "
            "count(d.id) FILTER (WHERE d.status='pending') AS pending, "
            "count(d.id) FILTER (WHERE d.status='dead') AS dead, "
            "count(d.id) FILTER (WHERE d.status='pending' AND d.attempts > 0) AS retrying, "
            "percentile_cont(0.95) WITHIN GROUP (ORDER BY extract(epoch FROM d.delivered_at - e.received_at)) "
            "FILTER (WHERE d.status='delivered') AS p95_seconds "
            "FROM subscribers s LEFT JOIN deliveries d ON d.subscriber=s.name "
            "LEFT JOIN events e ON e.id=d.event_id GROUP BY s.name ORDER BY s.name").fetchall()
    for s in subscribers:
        s.update(slo(s))
    return {"ledger": ledger, "providers": providers, "held": held, "vehicles": vehicles, "subscribers": subscribers}


def slo(s: dict) -> dict:
    """Success is measured over deliveries that have failed at least once or finished; queued ones are not failures."""
    bad = s["dead"] + s["retrying"]
    settled = s["delivered"] + bad
    success = s["delivered"] / settled if settled else 1.0
    burn = (1 - success) / (1 - SUCCESS_TARGET)
    alert = None
    if bad and success < SUCCESS_TARGET:
        alert = (f"Page: {s['name']} is failing. Check its endpoint status, wait for it to answer 2xx, "
                 f"then replay the dead letters. Nothing is deleted.")
    elif s["p95_seconds"] is not None and s["p95_seconds"] > LATENCY_TARGET_S:
        alert = f"Ticket: delivery latency to {s['name']} is over {LATENCY_TARGET_S} s at p95."
    return {"success": success, "burn_rate": burn, "alert": alert}
