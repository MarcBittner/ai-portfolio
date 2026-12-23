import re
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .pipeline import STEPS, Warehouse, model

MAX_VISITORS = 6
app = FastAPI(title="Loan and quote load desk")
lock = threading.Lock()
visitors: OrderedDict[str, Warehouse] = OrderedDict()


def warehouse(visitor: str) -> Warehouse:
    key = re.sub(r"[^A-Za-z0-9-]", "", visitor)[:40] or "shared"
    if key not in visitors:
        visitors[key] = Warehouse()
        while len(visitors) > MAX_VISITORS:
            visitors.popitem(last=False)[1].db.close()
    visitors.move_to_end(key)
    return visitors[key]


class Run(BaseModel):
    crash: bool = False


History = Query("as_applied", pattern="^(as_applied|current)$")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def state(history: str = History, x_visitor: str = Header("")) -> dict:
    with lock:
        return warehouse(x_visitor).state(history)


@app.post("/api/run")
def run(body: Run, x_visitor: str = Header("")) -> dict:
    with lock:
        return warehouse(x_visitor).run(body.crash)


@app.post("/api/map-column")
def map_column(x_visitor: str = Header("")) -> dict:
    with lock:
        warehouse(x_visitor).map_column()
        return {"mapped": True}


@app.post("/api/reset")
def reset(x_visitor: str = Header("")) -> dict:
    with lock:
        warehouse(x_visitor)
        visitors.popitem()[1].db.close()
        warehouse(x_visitor)
        return {"reset": True}


@app.get("/api/sql")
def sql() -> dict:
    return {name: model(name) for name in [*STEPS, "report", "schema"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "web" / "index.html")
