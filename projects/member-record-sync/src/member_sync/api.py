import threading
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, db, pipeline, quality

app = FastAPI(title="Member record sync")
con = db.connect()
lock = threading.Lock()
INDEX = "ix_txn_member"
LOOKUP = "select posted_on, amount from txn where source_id = 'C-0012' order by posted_on desc limit 20"


class RunRequest(BaseModel):
    bank: Literal["healthy", "flaky", "down"] = "healthy"


class Release(BaseModel):
    value: str = Field(max_length=100)


def rows(sql, *args):
    return [dict(r) for r in con.execute(sql, args)]


def state():
    last = rows("select * from run order by id desc limit 1")
    if last:
        last[0]["activities"] = rows("select * from activity where run_id = ? order by rowid", last[0]["id"])
    return {
        "day": rows("select n from day")[0]["n"],
        "run": last[0] if last else None,
        "pending": rows("select count(*) n from change_log c join watermark w using (system) where c.seq > w.seq")[0]["n"],
        "quarantine": rows("select * from quarantine where open = 1 order by id"),
        "golden": rows("select * from golden order by records desc, full_name"),
        "source_records": rows("select count(*) n from source_record")[0]["n"],
        "profile": quality.profile(rows("select * from source_record")),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def get_state():
    with lock:
        return state()


@app.get("/api/pipeline")
def definition():
    return pipeline.DEFINITION


@app.post("/api/run")
def run(body: RunRequest):
    with lock:
        pipeline.run(con, body.bank)
        return state()


@app.post("/api/next-day")
def next_day():
    with lock:
        if rows("select n from day")[0]["n"] > 1:
            raise HTTPException(409, "The next day's changes are already loaded. Press Reset sample data to start again.")
        db.add_changes(con, data.day_two())
        con.execute("update day set n = 2")
        con.commit()
        return state()


@app.post("/api/quarantine/{item}/release")
def release(item: int, body: Release):
    with lock:
        try:
            problem = pipeline.release(con, item, body.value)
        except KeyError:
            raise HTTPException(404, "That row is no longer held.") from None
        if problem:
            raise HTTPException(422, problem)
        return state()


@app.post("/api/reset")
def reset():
    with lock:
        db.reset(con)
        return state()


def timed_lookup():
    plan = "; ".join(r["detail"] for r in con.execute("explain query plan " + LOOKUP))
    started = time.perf_counter()
    for _ in range(20):
        con.execute(LOOKUP).fetchall()
    return {"sql": LOOKUP, "plan": plan, "ms": round((time.perf_counter() - started) * 1000 / 20, 3)}


@app.post("/api/tuning")
def tuning():
    with lock:
        con.execute(f"drop index if exists {INDEX}")
        before = timed_lookup()
        con.execute(f"create index {INDEX} on txn (source_id, posted_on)")
        after = timed_lookup()
        con.commit()
        return {"rows": rows("select count(*) n from txn")[0]["n"], "before": before, "after": after}
