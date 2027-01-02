"""The page and its three calls. Nothing a visitor sends is run or kept: the only input is one of three choices."""
import threading
from contextlib import asynccontextmanager
from enum import StrEnum
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from . import count, engine, warehouse, world

WEB = Path(__file__).parent / "web"
SCREEN_REQUEST = "R-2027-001"
# One warehouse at a time keeps the container inside its memory.
_one_at_a_time = threading.Lock()


class Choice(StrEnum):
    delete = "delete"
    code = "code"
    cut = "cut"


class Press(BaseModel):
    model_config = ConfigDict(extra="forbid")
    choice: Choice


def _day(value):
    return f"{value:%B} {value.day}, {value.year}"


def _result(choice):
    got = engine.run(SCREEN_REQUEST, choice)
    return got, {
        "choice": choice,
        "found": len([p for p in got.places if p["found"]]),
        "before": got.before,
        "after": got.after,
        "places": [{k: v for k, v in p.items() if k != "table"} for p in got.places],
        "missing": [{"place": dict(engine.PLACES)[table], "column": column,
                     "file": "dbt/models/sources.yml", "table": table.split(".")[1],
                     "line": f"- name: {column}\n  meta: {{personal_data: true}}"}
                    for table, column in (m["column"].rsplit(".", 1) for m in got.missing)],
        "stopped": got.stopped,
        "kept": [{"tickets": k["tickets"], "level": k["level"], "period": k["period"]} for k in got.kept],
        "record": [{"date": date, "step": step, "what": what} for _, date, step, what in got.record_rows()],
        "sql": got.sql,
    }


def _warm():
    for choice in Choice:
        with _one_at_a_time:
            count.cached(choice.value)


@asynccontextmanager
async def _lifespan(app):
    warehouse.base_path()
    threading.Thread(target=_warm, daemon=True).start()
    yield


app = FastAPI(title="Guest deletion count check", lifespan=_lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    show = next(s for s in world.shows() if s["show_id"] == world.SHOW_ON_SCREEN)
    request = world.request(SCREEN_REQUEST)
    mine = [ln for ln in world.lines() if ln["line_id"] in request["expect"]["lines"]]
    return {
        "request": {"number": request["no"], "name": request["name"], "email": request["email"],
                    "received": _day(world.TODAY), "show": _day(show["show_day"])},
        "rows": [{"order": ln["order_no"], "show": _day({s["show_id"]: s["show_day"] for s in world.shows()}
                                                        [ln["show_id"]]),
                  "tickets": ln["tickets"], "price": ln["price_type"], "seat": ln["seat"],
                  "bought": f"{ln['bought_at']:%b} {ln['bought_at'].day}, {ln['bought_at']:%H:%M}"}
                 for ln in mine],
    }


@app.post("/api/run")
def run(press: Press):
    with _one_at_a_time:
        got, body = _result(press.choice.value)
        got.wh.con.close()
        body["all"] = count.cached(press.choice.value)
    return body


@app.get("/api/record.csv")
def record(choice: Choice):
    with _one_at_a_time:
        got = engine.run(SCREEN_REQUEST, choice.value)
        text = got.record_csv()
        got.wh.con.close()
    return Response(text, media_type="text/csv",
                    headers={"content-disposition": f'attachment; filename="record-{SCREEN_REQUEST}.csv"'})
