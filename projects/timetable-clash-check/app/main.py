from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import desk, presets, updates

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"
Short = Field(max_length=60)


class Change(BaseModel):
    type: Literal["move", "add"]
    class_: str = Field(alias="class", max_length=60)
    period: int
    teacher: int | None = None
    new: str | None = Field(None, max_length=60)
    who: Literal["Counselor", "Principal"] = "Counselor"
    at: str = Field("", max_length=40)


class List(BaseModel):
    changes: list[Change] = Field(default_factory=list, max_length=desk.MAX_CHANGES)

    def plain(self):
        return [c.model_dump(by_alias=True) for c in self.changes]


class One(List):
    change: Change
    who: Literal["Counselor", "Principal"] = "Counselor"


class Line(List):
    a: str = Short
    b: str = Short


class Undo(List):
    index: int = Field(ge=0)


@app.exception_handler(desk.Refused)
def refused(_, error):
    return JSONResponse({"refused": str(error)})


def page(changes):
    return {"changes": changes, "clashes": desk.clashes(changes), "classes": desk.timetable(changes), "record": desk.record(changes)}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {
        "students": len(desk.BASE["students"]),
        "requests": sum(map(len, desk.WANTS.values())),
        "courses": len(desk.BASE["courses"]),
        "periods": desk.BASE["periods"],
        "teachers": [{"id": i, **t} for i, t in enumerate(desk.TEACHERS)],
        "departments": {c: v["dept"] for c, v in desk.BASE["courses"].items()},
        "classes": len(desk.BASE["classes"]),
        "presets": presets.PRESETS,
    }


@app.post("/api/state")
def state(body: List):
    return page(body.plain())


@app.post("/api/line")
def line(body: Line):
    return desk.behind(body.plain(), body.a, body.b)


@app.post("/api/preview")
def preview(body: One):
    changes = body.plain()
    change = body.change.model_dump(by_alias=True)
    if change["type"] == "add":
        change = desk.take(changes, change, body.who, "")[-1]
    return {**desk.compare(changes, change), "what": desk.describe(change).replace("Moved", "Move").replace("Added", "Add"), "change": change}


@app.post("/api/take")
def take(body: One):
    return page(desk.take(body.plain(), body.change.model_dump(by_alias=True), body.who, datetime.now(UTC).isoformat(timespec="seconds")))


@app.post("/api/undo")
def undo(body: Undo):
    changes = body.plain()
    if body.index >= len(changes):
        raise desk.Refused("There is no such change.")
    return page(desk.undo(changes, body.index))


@app.get("/api/update/{name}")
def update(name: Literal["tonight", "repaired"]):
    return updates.run(name)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
