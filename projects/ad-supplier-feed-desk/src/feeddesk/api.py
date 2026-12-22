from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import data
from .warehouse import CHECKS, FIXES, Desk, bigquery_sql

WEB = Path(__file__).parent / "web"
app = FastAPI(title="Ad supplier feed desk")
desk = Desk()


def _known(supplier: str) -> str:
    if supplier not in data.SUPPLIERS:
        raise HTTPException(404, "Unknown feed")
    return supplier


def _board() -> dict:
    with desk.lock:
        feeds = [{**f, "warehouse_rows": desk.warehouse_rows(s),
                  "suggested_fix_label": FIXES[f["suggested_fix"]]["label"] if f["suggested_fix"] else None}
                 for s, f in ((s, desk.feeds[s]) for s in data.SUPPLIERS)]
        return {"run_date": data.RUN_DATE.isoformat(), "feeds": feeds,
                "clients": desk.rows("client_totals", run_date=data.RUN_DATE.isoformat()),
                "log": list(reversed(desk.log))[:30]}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/board")
def board():
    return _board()


@app.post("/api/reset")
def reset():
    desk.reset()
    return _board()


@app.post("/api/feeds/{supplier}/fix")
def fix(supplier: str):
    try:
        desk.apply_fix(_known(supplier))
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    return _board()


@app.post("/api/feeds/{supplier}/receive")
def receive(supplier: str):
    try:
        desk.receive(_known(supplier))
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    return _board()


@app.post("/api/feeds/{supplier}/rerun")
def rerun(supplier: str):
    with desk.lock:
        arrived = desk.feeds[_known(supplier)]["arrived"]
        desk.process(supplier)["arrived"] = arrived
    return _board()


@app.get("/api/feeds/{supplier}/note")
def note(supplier: str):
    try:
        return {"note": desk.supplier_note(_known(supplier))}
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@app.get("/api/runbook")
def runbook():
    """Built from the same contracts and checks the pipeline runs, so it cannot fall behind them."""
    return {
        "columns": data.COLUMNS,
        "feeds": [{"name": s["name"], "due": s["due"], "placements": s["placements"]} for s in data.SUPPLIERS.values()],
        "checks": list(CHECKS.values()),
        "fixes": [f["label"] for f in FIXES.values()],
        "sql": {name: bigquery_sql(name) for name in ("schema", "stage", "merge")},
    }


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(WEB / "app.js")
