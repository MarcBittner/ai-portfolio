import json
import os
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import data, db, draft, models, release

app = FastAPI(title="Maintenance alerts to work orders")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


class Review(BaseModel):
    approve: bool
    correct_mode: str | None = None


def _machine(c, asset_id: str) -> dict:
    for m in db.machines(c):
        if m["id"] == asset_id:
            return m
    raise HTTPException(404, "No such machine")


def _version(name: str) -> str:
    if name not in models.VERSIONS:
        raise HTTPException(404, "No such version")
    return name


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/board")
def board() -> dict:
    with db.connect() as c:
        version = db.production(c)
        detect = models.VERSIONS[version]["detect"]
        machines = [{"id": m["id"], "name": m["name"], "area": m["area"], "alert": detect(m["change"], m["now"]),
                     "change": m["change"], "now": m["now"]} for m in db.machines(c)]
        monitoring = c.execute(
            "SELECT version, count(*) AS drafts, count(*) FILTER (WHERE status = 'approved') AS approved, "
            "count(*) FILTER (WHERE status = 'rejected') AS rejected, "
            "round(percentile_cont(0.5) WITHIN GROUP (ORDER BY ms)::numeric, 1)::float AS median_ms "
            "FROM draft GROUP BY version ORDER BY version").fetchall()
        added = c.execute("SELECT count(*) AS n FROM eval_case WHERE source = 'technician'").fetchone()["n"]
    return {"version": version, "versions": {k: v["name"] for k, v in models.VERSIONS.items()},
            "machines": machines, "monitoring": monitoring, "corrections": added, "modes": data.LABELS}


@app.get("/api/machines/{asset_id}/readings")
def readings(asset_id: str) -> list[dict]:
    with db.connect() as c:
        _machine(c, asset_id)
        return c.execute("SELECT hour, vibration, temperature, current FROM reading WHERE asset_id = %s ORDER BY hour",
                         (asset_id,)).fetchall()


@app.post("/api/machines/{asset_id}/draft")
def make_draft(asset_id: str) -> dict:
    started = time.perf_counter()
    with db.connect() as c:
        m = _machine(c, asset_id)
        version = db.production(c)
        v = models.VERSIONS[version]
        found = db.search(c, v["search"], models.symptoms(m['change']), m["kind"])
        order = draft.build(m, version, found)
        ms = (time.perf_counter() - started) * 1000
        did = c.execute("INSERT INTO draft (asset_id, version, body, ms) VALUES (%s,%s,%s,%s) RETURNING id",
                        (asset_id, version, json.dumps(order.model_dump()), ms)).fetchone()["id"]
    return {"id": did, "version": version, "order": order.model_dump(), "found": found, "status": "waiting"}


@app.post("/api/drafts/{draft_id}/reword")
def reword(draft_id: int, request: Request) -> dict:
    with db.connect() as c:
        row = c.execute("SELECT * FROM draft WHERE id = %s", (draft_id,)).fetchone()
        if not row:
            raise HTTPException(404, "No such draft")
        order = draft.WorkOrder(**row["body"])
        found = c.execute("SELECT * FROM work_order WHERE id = ANY(%s) ORDER BY id", (order.cites,)).fetchall()
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    order = draft.reword(order, found, visitor)
    with db.connect() as c:
        c.execute("UPDATE draft SET body = %s WHERE id = %s", (json.dumps(order.model_dump()), draft_id))
    return order.model_dump()


@app.post("/api/drafts/{draft_id}/review")
def review(draft_id: int, body: Review) -> dict:
    if not body.approve and body.correct_mode not in data.MODES:
        raise HTTPException(422, "Say what was really wrong")
    status = "approved" if body.approve else "rejected"
    with db.connect() as c:
        row = c.execute("UPDATE draft SET status = %s, correct_mode = %s WHERE id = %s AND status = 'waiting' "
                        "RETURNING asset_id", (status, body.correct_mode, draft_id)).fetchone()
        if not row:
            raise HTTPException(409, "This draft was already reviewed or no longer exists")
        if not body.approve:
            m = _machine(c, row["asset_id"])
            db.add_case(c, m["kind"], m["change"], m["now"], body.correct_mode, "technician")
    return {"status": status}


@app.post("/api/releases/{version}/check")
def check(version: str) -> dict:
    with db.connect() as c:
        return release.gate(c, _version(version))


@app.post("/api/releases/{version}/promote")
def promote(version: str) -> dict:
    with db.connect() as c:
        result = release.gate(c, _version(version))
        if not result["passed"]:
            raise HTTPException(409, "The release check failed")
        c.execute("UPDATE release SET version = %s", (version,))
    return {"version": version}


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
