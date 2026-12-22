import base64
import json
import os
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from . import contracts, pipeline

PAGE = (Path(__file__).parent / "index.html").read_text()
LOCK = threading.Lock()
DB: dict = {}
MAX_MINUTE = 4 * 24 * 60


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def run(work):
    """One request, one transaction. Visitors share the simulation, so requests take turns."""
    with LOCK:
        if "c" not in DB or DB["c"].closed or DB["c"].broken:
            DB["c"] = connect()
        with DB["c"].transaction():
            DB["c"].execute("SET LOCAL search_path = scanpipe")
            result = work(DB["c"])
        DB["c"].commit()
        return result


@asynccontextmanager
async def lifespan(_app):
    run(pipeline.reset)
    yield


app = FastAPI(title="Bathroom sensor pipeline", lifespan=lifespan)


def log_request(action: str, snapshot: dict) -> dict:
    print(json.dumps({"action": action, "clock": snapshot["clock"], **snapshot["slo"]}), file=sys.stdout, flush=True)
    return snapshot


def act(name: str, work):
    def both(db):
        work(db)
        return pipeline.state(db)

    return log_request(name, run(both))


@app.get("/health")
def health():
    run(lambda db: db.execute("SELECT 1"))
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE


@app.get("/api/state")
def get_state():
    return run(pipeline.state)


@app.post("/api/reset")
def reset():
    return act("reset", pipeline.reset)


@app.post("/api/run")
def advance(minutes: int = Query(15, ge=15, le=120)):
    def work(db):
        if pipeline.system(db)["minute"] >= MAX_MINUTE:
            pipeline.reset(db)
        pipeline.advance(db, minutes)

    return act("run", work)


@app.post("/api/wifi")
def wifi(down: bool):
    return act("wifi", lambda db: pipeline.set_wifi(db, down))


@app.post("/api/ehr")
def ehr(broken: bool):
    return act("ehr", lambda db: pipeline.set_ehr(db, broken))


@app.post("/api/release")
def release():
    return act("release", pipeline.start_release)


@app.post("/api/replay")
def replay():
    return act("replay", pipeline.replay)


@app.post("/api/alerts/{alert_id}/ack")
def ack_alert(alert_id: int):
    def work(db):
        if not db.execute("UPDATE care_alert SET acked = true WHERE id = %s", (alert_id,)).rowcount:
            raise HTTPException(404, "no such alert")
        pipeline.note(db, "alert", f"Alert {alert_id} acknowledged by care staff (audit entry)")

    return act("ack-alert", work)


@app.post("/api/incidents/{incident_id}/ack")
def ack_incident(incident_id: int):
    def work(db):
        if not db.execute("UPDATE incident SET acked = true WHERE id = %s", (incident_id,)).rowcount:
            raise HTTPException(404, "no such incident")
        pipeline.note(db, "on-call", f"Incident {incident_id} acknowledged by the engineer on call")

    return act("ack-incident", work)


@app.get("/api/alerts/{alert_id}/trace")
def trace(alert_id: int):
    found = run(lambda db: pipeline.trace(db, alert_id))
    if not found:
        raise HTTPException(404, "no such alert")
    if found["image"]:
        found["image"] = "data:image/png;base64," + base64.b64encode(found["image"]).decode()
    return found


class Upload(BaseModel):
    device_id: str = Field(max_length=20)
    seq: int = Field(ge=1, le=1_000_000)
    captured: int = Field(ge=0, le=MAX_MINUTE)
    features: dict
    image_b64: str = Field(max_length=200_000)
    sha256: str = Field(max_length=64)
    signature: str = Field(max_length=64)


@app.post("/api/intake")
def intake(upload: Upload):
    """The device-facing endpoint. Each upload is signed with that device's key."""

    def work(db):
        outcome = pipeline.intake(
            db, upload.device_id, upload.seq, upload.captured, upload.features,
            base64.b64decode(upload.image_b64, validate=True), upload.sha256, upload.signature,
        )
        pipeline.work_queue(db)
        return {"outcome": outcome}

    try:
        return run(work)
    except (contracts.Rejected, ValueError) as why:
        raise HTTPException(401 if "signature" in str(why) else 422, str(why)) from why


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    snapshot = run(pipeline.state)
    lines = [f'scanpipe_{c["stage"].lower().replace(" ", "_")} {c["value"]}' for c in snapshot["chain"]]
    lines += [f"scanpipe_{name} {value}" for name, value in snapshot["slo"].items()]
    lines.append(f"scanpipe_open_incidents {sum(1 for i in snapshot['incidents'] if not i['resolved'])}")
    return "\n".join(lines) + "\n"
