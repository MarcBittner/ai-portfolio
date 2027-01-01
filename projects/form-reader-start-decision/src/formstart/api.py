"""Two reads and a page. Nothing is stored and nothing a visitor sends is kept."""

import threading
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from formstart.count import count
from formstart.data import MAIN_SEED, MAIN_WORLD, make_cases
from formstart.report import as_csv, report

STATIC = Path(__file__).parent / "static"
Done = Literal["nothing", "training", "income"]

app = FastAPI(title="May we start the AI form reader?", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_cases = make_cases(MAIN_SEED, MAIN_WORLD)
_counted: dict = {}
_ready = threading.Lock()


def counted():
    # Counted once per server start; the first caller waits if the count is still running.
    with _ready:
        if not _counted:
            _counted.update(count())
    return _counted


threading.Thread(target=counted, daemon=True).start()


@lru_cache(maxsize=3)
def result(done):
    return report(*_cases, done, counted())


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/check")
def check(done: Done = "nothing"):
    return result(done)


@app.get("/api/groups.csv")
def groups_csv(done: Done = "nothing"):
    headers = {"Content-Disposition": f'attachment; filename="groups-{done}.csv"'}
    return Response(as_csv(result(done)), media_type="text/csv; charset=utf-8", headers=headers)
