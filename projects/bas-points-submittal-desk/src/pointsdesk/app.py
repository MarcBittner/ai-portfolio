import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, rules

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="BAS points and submittal desk")
_lock = threading.Lock()
_results: dict[tuple[str, str], dict] = {}
_revisions: dict[str, str] = {}
_selected: dict[str, str] = {}


class Selection(BaseModel):
    model: str


class Revision(BaseModel):
    revision: Literal["A", "B"]


class Check(BaseModel):
    result: Literal["Pass", "Fail"]
    note: str = Field(default="", max_length=200)


def _equipment(eq_id):
    eq = data.equipment(eq_id)
    if not eq:
        raise HTTPException(404, "Unknown equipment")
    return eq


def _state():
    out = []
    for eq in data.EQUIPMENT:
        model = _selected.get(eq["id"])
        chosen = next((c for c in data.CONTROLLERS if c["model"] == model), None)
        points = [{**p, "object": rules.object_name(eq["id"], p["tag"]),
                   "checkout": _results.get((eq["id"], p["tag"]))} for p in eq["points"]]
        rev = _revisions.get(eq["id"], "A")
        out.append({"id": eq["id"], "title": eq["title"], "sequence": eq["sequence"], "points": points,
                    "selected": model, "fit": rules.fit(eq, chosen) if chosen else None,
                    "review": rules.review(eq, rev)})
    return {"equipment": out, "controllers": data.CONTROLLERS, "progress": rules.progress(_results),
            "spare_percent": round(rules.SPARE * 100)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    with _lock:
        return _state()


@app.post("/api/equipment/{eq_id}/controller")
def select(eq_id: str, body: Selection):
    _equipment(eq_id)
    if body.model not in {c["model"] for c in data.CONTROLLERS}:
        raise HTTPException(422, "Unknown controller")
    with _lock:
        _selected[eq_id] = body.model
        return _state()


@app.post("/api/equipment/{eq_id}/smallest-fit")
def pick(eq_id: str):
    model = rules.smallest_fit(_equipment(eq_id))
    if not model:
        raise HTTPException(409, "No controller in the list fits this equipment")
    with _lock:
        _selected[eq_id] = model
        return _state()


@app.post("/api/equipment/{eq_id}/submittal")
def submittal(eq_id: str, body: Revision):
    _equipment(eq_id)
    with _lock:
        _revisions[eq_id] = body.revision
        return _state()


@app.post("/api/equipment/{eq_id}/points/{tag}/checkout")
def checkout(eq_id: str, tag: str, body: Check):
    if tag not in {p["tag"] for p in _equipment(eq_id)["points"]}:
        raise HTTPException(404, "Unknown point")
    note = body.note.strip()
    if body.result == "Fail" and not note:
        raise HTTPException(422, "A failed point needs a note for the punch list")
    with _lock:
        _results[(eq_id, tag)] = {"result": body.result, "note": note}
        return _state()


@app.post("/api/reset")
def reset():
    with _lock:
        _results.clear()
        _revisions.clear()
        _selected.clear()
        return _state()


def _download(text, name):
    return PlainTextResponse(text, media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/points.csv")
def points_csv():
    with _lock:
        return _download(rules.points_csv(_results), "points-schedule.csv")


@app.get("/api/equipment/{eq_id}/comments.csv")
def comments_csv(eq_id: str):
    eq = _equipment(eq_id)
    with _lock:
        return _download(rules.comments_csv(eq, _revisions.get(eq_id, "A")), f"{eq_id}-review-comments.csv")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
