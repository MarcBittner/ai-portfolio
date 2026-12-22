import os
import threading
import time
from datetime import datetime, timedelta
from enum import IntEnum

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy import func, insert, literal_column, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from . import db, schemas, sim
from .tables import DayAhead, Node, RealTime, Rejected

app = FastAPI(title="Nodal price explorer")
app.add_middleware(GZipMiddleware, minimum_size=2000)
# Visitors share one database, so publishing and resetting take turns.
write_lock = threading.Lock()


def latest(s: Session) -> datetime:
    return s.scalar(select(func.max(RealTime.ts)))


def timing(started: float, rows: int) -> schemas.Timing:
    return schemas.Timing(query_ms=round((time.perf_counter() - started) * 1000, 1), rows_read=rows)


class Range(IntEnum):
    day = 24
    three_days = 72
    week = 168


def hour_of(column):
    return func.date_trunc(literal_column("'hour'"), column)


@app.get("/health")
def health():
    with db.session() as s:
        return {"status": "ok", "latest": latest(s)}


@app.get("/api/market", response_model=schemas.Market)
def market():
    """Latest accepted price per node, joined to the day-ahead price for that hour."""
    started = time.perf_counter()
    with db.session() as s:
        at = latest(s)
        newest = (select(RealTime).where(RealTime.ts > at - timedelta(hours=6))
                  .ext(distinct_on(RealTime.node_id)).order_by(RealTime.node_id, RealTime.ts.desc()).subquery())
        rows = s.execute(
            select(Node.code, Node.kind, Node.zone, Node.x, Node.y, newest.c.lmp, newest.c.energy,
                   newest.c.congestion, newest.c.loss, newest.c.ts, DayAhead.lmp.label("day_ahead"))
            .join(newest, newest.c.node_id == Node.id)
            .join(DayAhead, (DayAhead.node_id == Node.id) & (DayAhead.ts == hour_of(newest.c.ts)))
            .order_by(Node.code)).mappings().all()
        rejected = s.scalar(select(func.count()).select_from(Rejected))
    nodes = [{**r, "gap": round(r["lmp"] - r["day_ahead"], 2), "stale": r["ts"] < at} for r in rows]
    return {"at": at, "nodes": nodes, "rejected": rejected, "timing": timing(started, len(rows))}


@app.get("/api/nodes/{code}/series", response_model=schemas.Series)
def series(code: str, hours: Range = Range.day):
    """Long ranges are averaged by hour in the database so the browser never gets more than it can draw."""
    started = time.perf_counter()
    bucket = 15 if hours == 24 else 60
    with db.session() as s:
        node = s.scalar(select(Node).where(Node.code == code))
        if node is None:
            raise HTTPException(404, "unknown node")
        since = latest(s) - timedelta(hours=hours)
        ts = RealTime.ts if bucket == 15 else hour_of(RealTime.ts)
        rt = (select(ts.label("ts"), *[func.avg(getattr(RealTime, k)).label(k) for k in
                                       ("lmp", "energy", "congestion", "loss")], func.count().label("n"))
              .where(RealTime.node_id == node.id, RealTime.ts > since).group_by(ts).subquery())
        rows = s.execute(
            select(rt, DayAhead.lmp.label("day_ahead"))
            .join(DayAhead, (DayAhead.node_id == node.id) & (DayAhead.ts == hour_of(rt.c.ts)))
            .order_by(rt.c.ts)).mappings().all()
    points = [{k: (v if k == "ts" else round(v, 2)) for k, v in r.items() if k != "n"} for r in rows]
    return {"code": code, "zone": node.zone, "bucket_minutes": bucket, "points": points,
            "timing": timing(started, sum(r["n"] for r in rows))}


@app.get("/api/breaks", response_model=list[schemas.Break])
def breaks():
    """The worst real-time against day-ahead interval of each node in the last 24 hours, biggest first."""
    with db.session() as s:
        gap = RealTime.lmp - DayAhead.lmp
        worst = (select(Node.code, Node.zone, RealTime.ts, RealTime.lmp.label("real_time"),
                        DayAhead.lmp.label("day_ahead"), gap.label("gap"),
                        (RealTime.energy - DayAhead.energy).label("energy"),
                        (RealTime.congestion - DayAhead.congestion).label("congestion"),
                        (RealTime.loss - DayAhead.loss).label("loss"))
                 .join(RealTime, RealTime.node_id == Node.id)
                 .join(DayAhead, (DayAhead.node_id == Node.id) & (DayAhead.ts == hour_of(RealTime.ts)))
                 .where(RealTime.ts > latest(s) - timedelta(hours=24))
                 .ext(distinct_on(Node.id)).order_by(Node.id, func.abs(gap).desc()).subquery())
        rows = s.execute(select(worst).order_by(func.abs(worst.c.gap).desc()).limit(6)).mappings().all()
    return [{**r, "gap": round(r["gap"], 2), "driver": max(("congestion", "energy", "loss"), key=lambda k: abs(r[k]))}
            for r in rows]


@app.get("/api/rejected", response_model=list[schemas.RejectedReading])
def rejected():
    with db.session() as s:
        return s.scalars(select(Rejected).order_by(Rejected.id.desc()).limit(10)).all()


@app.post("/api/intervals/next", response_model=schemas.Published)
def publish_next():
    """Take the next interval from the feed; store the rows that validate and record why the others did not."""
    with write_lock, db.session() as s, s.begin():
        at = latest(s) + sim.STEP
        if at >= sim.NOW + timedelta(hours=24):
            raise HTTPException(409, "end of sample data: press Reset sample data")
        ids = dict(s.execute(select(Node.code, Node.id)).all())
        good, bad = [], []
        for raw in sim.feed(at, int((at - sim.NOW) / sim.STEP) - 1):
            try:
                reading = schemas.Reading.model_validate(raw)
                good.append({"node_id": ids[reading.node_code], **reading.model_dump(exclude={"node_code"})})
            except ValidationError as e:
                err = e.errors()[0]
                field = ".".join(map(str, err["loc"]))
                reason = f"{field}: {err['msg']}" if field else err["msg"].removeprefix("Value error, ")
                bad.append(Rejected(ts=at, node_code=raw["node_code"], reason=reason[:200]))
        s.execute(insert(RealTime), good)
        s.add_all(bad)
        out = [schemas.RejectedReading.model_validate(r) for r in bad]
    return {"at": at, "accepted": len(good), "rejected": out}


@app.post("/api/reset", status_code=204)
def reset():
    with write_lock:
        db.reset()


if os.path.isdir(dist := os.environ.get("WEB_DIST", "web/dist")):
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
