"""The web app. Each visitor's clicks are kept in memory under a random cookie, never shared."""

import os
import secrets
from collections import OrderedDict
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from . import produce, view
from .checks import DEPTHS, PLACES, Store
from .people import LAWYER

HERE = Path(__file__).parent
DB = Path(os.environ.get("SENDCHECK_DB", "build/data.sqlite"))
MAX_VISITS = 500


def known_depth(value: int) -> int:
    if value not in DEPTHS:
        raise ValueError(f"depth must be one of {DEPTHS}")
    return value


Depth = Annotated[int, AfterValidator(known_depth)]

app = FastAPI(title="Document production release check")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
visits: OrderedDict[str, dict] = OrderedDict()


@lru_cache(maxsize=2)
def open_store(path: Path) -> Store:
    return Store(path)


def store() -> Store:
    return open_store(DB)


def reset_all() -> None:
    visits.clear()


def visit(token: str | None, response: Response) -> dict:
    if token not in visits:
        token = secrets.token_urlsafe(18)
        visits[token] = {"decisions": {}, "record": [], "last": None}
        response.set_cookie("visit", token, httponly=True, samesite="lax")
        while len(visits) > MAX_VISITS:
            visits.popitem(last=False)
    visits.move_to_end(token)
    return visits[token]


def peek(token: str | None) -> dict:
    return visits.get(token or "", {"decisions": {}, "record": [], "last": None})


class Check(BaseModel):
    depth: Depth


class Decide(BaseModel):
    depth: Depth
    family: int
    action: Literal["send", "keep"]
    reason: str = Field(min_length=1, max_length=200)


def checked(state: dict, depth: int) -> dict:
    s = store()
    run = s.run(depth, state["decisions"])
    out = view.result(s, run, s.run(depth))
    last = state["last"]
    out["before_after"] = None
    if last and last["depth"] != depth and out["found"] is not None:
        out["before_after"] = (f"Before: about {last['found']} of 100 relevant documents found, ${last['cost']:,}. "
                               f"Now: about {out['found']} of 100, ${out['cost']:,} of ${out['budget']:,}.")
    state["last"] = {"depth": depth, "found": out["found"], "cost": out["cost"]}
    out["record"] = state["record"]
    return out


@app.get("/")
async def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
async def health():
    store()
    return {"status": "ok"}


@app.post("/api/check")
async def check(body: Check, response: Response, visit_id: str | None = Cookie(None, alias="visit")):
    return checked(visit(visit_id, response), body.depth)


@app.post("/api/decide")
async def decide(body: Decide, response: Response, visit_id: str | None = Cookie(None, alias="visit")):
    reason = body.reason.strip()
    if not reason:
        raise HTTPException(422, "Give a reason. It goes into the record.")
    state = visit(visit_id, response)
    s = store()
    hold = next((h for h in s.run(body.depth, state["decisions"]).holds if h.family == body.family), None)
    if hold is None:
        raise HTTPException(409, "That document is not waiting for a decision.")
    state["decisions"][body.family] = body.action
    state["record"].append({
        "name": LAWYER,
        "time": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "action": "send" if body.action == "send" else "keep back",
        "document": s.file(hold.fid)["title"],
        "reason": reason,
    })
    return checked(state, body.depth)


@app.post("/api/reset")
async def reset(visit_id: str | None = Cookie(None, alias="visit")):
    visits.pop(visit_id or "", None)
    return {"status": "reset"}


@app.get("/api/place/{place}")
async def place(place: str, depth: Depth, page: int = 0, visit_id: str | None = Cookie(None, alias="visit")):
    if place not in PLACES:
        raise HTTPException(404, "No such place.")
    s = store()
    fids = s.run(depth, peek(visit_id)["decisions"]).places[place]
    page = max(page, 0)
    return {"name": view.PLACE_NAMES[place], "total": len(fids), "page": page,
            "files": [view.file_brief(s, i) for i in fids[page * 50 : page * 50 + 50]]}


@app.get("/api/file/{fid}")
async def one_file(fid: int):
    s = store()
    if fid not in s.collected and fid not in s.rows:
        raise HTTPException(404, "No such file.")
    f = s.file(fid)
    note = ""
    if fid not in s.rows:
        note = ("Collected, but processing left no record of it: it is password protected or damaged. Nobody, and no "
                "software, has read it.")
    elif f["copy_of"]:
        note = "Exact copy (same MD5 fingerprint) of a file in: " + s.rows[f["copy_of"]]["custodian"] + "."
    return {**view.file_brief(s, fid), "to": f["recipients"], "text": f["text"], "note": note, "md5": f["md5"]}


@app.get("/api/hold/{family}")
async def one_hold(family: int, depth: Depth, visit_id: str | None = Cookie(None, alias="visit")):
    s = store()
    run = s.run(depth, peek(visit_id)["decisions"])
    hold = next((h for h in run.holds if h.family == family), None)
    if hold is None:
        raise HTTPException(409, "That document is not held.")
    files = []
    for i in s.members[family]:
        f = s.file(i)
        files.append({**view.file_brief(s, i), "to": f["recipients"], "text": f["text"], "stopped": i == hold.fid})
    compare = None
    if hold.source:
        compare = s.side_by_side(hold.fid, hold.source)
        compare["kept_file"] = view.file_brief(s, hold.source)
        compare["share"] = round(hold.share * 100)
    return {"files": files, "compare": compare}


@app.get("/api/production.zip")
async def production(depth: Depth, visit_id: str | None = Cookie(None, alias="visit")):
    s = store()
    run = s.run(depth, peek(visit_id)["decisions"])
    if run.holds:
        raise HTTPException(409, view.blocked(run))
    return Response(produce.package(s, run), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="production.zip"'})
