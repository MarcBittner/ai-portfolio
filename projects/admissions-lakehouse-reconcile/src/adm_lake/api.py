"""HTTP API and the single page."""

import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import migrate, pipeline
from .store import Store

app = FastAPI(title="Admissions lakehouse reconcile")
store = Store()
lock = threading.Lock()


class RunRequest(BaseModel):
    fault: Literal["none", "ticketing_down", "pos_empty"] = "none"


def loads():
    newest = store.day
    sources = store.rows(
        "SELECT source, row_version AS watermark FROM ops.watermark ORDER BY source DESC",
    )
    for s in sources:
        name = s["source"]
        s["name"] = pipeline.NAMES[name]
        s["data_through"] = store.db.execute(f"SELECT MAX(business_date) FROM silver.{name}").fetchone()[0]
        s["rows"] = store.db.execute(f"SELECT COUNT(*) FROM silver.{name}").fetchone()[0]
        s["waiting"] = store.db.execute(f"SELECT COUNT(*) FROM src.{name} WHERE row_version > ?", [s["watermark"]]).fetchone()[0]
        s["days_behind"] = (newest - s["data_through"]).days
    last = store.db.execute("SELECT MAX(run_id) FROM ops.run").fetchone()[0]
    return {
        "business_date": newest,
        "sources": sources,
        "activities": store.rows("SELECT name, status, attempts, rows_moved, note FROM ops.activity WHERE run_id = ? ORDER BY step", [last]),
        "run": store.rows("SELECT run_id, run_date, status FROM ops.run WHERE run_id = ?", [last])[0],
        "alerts": store.rows("SELECT run_id, activity, message, addressed_to FROM ops.alert ORDER BY run_id DESC LIMIT 5"),
    }


def report(month):
    months = [r[0] for r in store.db.execute("SELECT DISTINCT month FROM gold.site_month ORDER BY month DESC").fetchall()]
    month = month if month in months else months[0]
    rows = store.rows("SELECT * FROM gold.site_month WHERE month = ? ORDER BY site", [month])
    for r in rows:
        for k in ("admission_revenue", "in_venue_revenue"):
            r[k] = float(r[k])
    return {"month": month, "months": months, "rows": rows, "definition": pipeline.sql("metrics.sql")}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/migration")
def migration():
    with lock:
        return migrate.compare(store.db)


@app.get("/api/migration/rows")
def migration_rows(table: str, site: str, month: str):
    with lock:
        if table not in migrate.TABLES:
            raise HTTPException(404, "No such table")
        return migrate.rows_that_differ(store.db, table, site, month)


@app.post("/api/migration/reload")
def reload():
    with lock:
        migrate.reload_differences(store.db)
        return migrate.compare(store.db)


@app.get("/api/loads")
def get_loads():
    with lock:
        return loads()


@app.post("/api/loads/next-day")
def next_day():
    with lock:
        if (store.day - store.rows("SELECT MIN(business_date) AS d FROM src.ticket")[0]["d"]).days > 120:
            raise HTTPException(409, "The sample calendar is full. Press Reset sample data.")
        store.open_next_day()
        return loads()


@app.post("/api/loads/run")
def run_load(request: RunRequest):
    with lock:
        pipeline.run(store.db, store.day, request.fault)
        return loads()


@app.get("/api/report")
def get_report(month: str = ""):
    with lock:
        return report(month)


@app.post("/api/reset")
def reset():
    with lock:
        store.reset()
        return {"status": "ok"}
