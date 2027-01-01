"""The page and its small API. State is one little record per visitor, in memory."""

import os
import secrets
from collections import OrderedDict
from functools import cache
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import release
from .recipes import fill

WEB = Path(__file__).parent / "web"
MAX_VISITORS = 500
COOKIE = "visitor"
NUMBER = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
SHEET_PIECES = [i for i, p in release.PIECES.items() if p["sheet"]]
ORDER = {"held": 0, "person": 1, "go": 2}

app = FastAPI(title="Product fact content check", docs_url=None, redoc_url=None, openapi_url=None)
visitors: OrderedDict[str, dict] = OrderedDict()


def fresh() -> dict:
    return {"sheet": "today", "checked": None, "previous": None, "approved": set(), "had": set()}


def visitor(request: Request, response: Response) -> dict:
    key = request.cookies.get(COOKIE, "")
    if key not in visitors:
        key = secrets.token_urlsafe(16)
        visitors[key] = fresh()
        response.set_cookie(COOKIE, key, httponly=True, samesite="lax")
        while len(visitors) > MAX_VISITORS:
            visitors.popitem(last=False)
    visitors.move_to_end(key)
    return visitors[key]


@cache
def results(sheet: str) -> dict:
    return release.run(sheet)


@cache
def scores(sheet: str) -> dict:
    return release.scores(sheet)


def plural(n: int, one: str, many: str) -> str:
    return f"{NUMBER[n]} {one if n == 1 else many}"


def sentence(state: dict) -> dict:
    now = results(state["checked"])
    go = [i for i in SHEET_PIECES if now[i]["verdict"] == "go"]
    held = sum(now[i]["verdict"] == "held" for i in SHEET_PIECES)
    person = len(SHEET_PIECES) - len(go) - held
    main = f"{len(go)} can go on the shop page, {held} {'is' if held == 1 else 'are'} held"
    if person:
        main += f", {person} {'needs' if person == 1 else 'need'} a person"
    change = None
    if state["previous"] and state["previous"] != state["checked"]:
        before = results(state["previous"])
        was = [i for i in SHEET_PIECES if before[i]["verdict"] == "go"]
        down = [i for i in state["had"] if now[i]["verdict"] != "go"]
        lost = [i for i in was if i not in go]
        up = [i for i in go if i not in was]
        parts = []
        if state["had"]:
            if down:
                parts.append(plural(len(down), "approved piece must", "approved pieces must") + " come down")
        elif lost:
            parts.append(plural(len(lost), "piece that could go out is", "pieces that could go out are") + " now held")
        if up:
            parts.append(plural(len(up), "held piece is", "held pieces are") + " right now")
        tail = ", ".join(parts) or "no piece changes its answer"
        change = f"Before: {len(was)} could go out. Now: {len(go)}. {tail[0].upper()}{tail[1:]}."
    return {"main": main, "change": change}


def piece_view(pid: str, state: dict) -> dict:
    piece = release.PIECES[pid]
    out = {"id": pid, "kind": piece["kind"], "text": piece.get("text"), "alt": piece.get("alt"),
           "image": f"/pictures/{piece['file']}" if piece["kind"] == "picture" else None,
           "recipe_title": None, "result": None}
    if state["checked"]:
        result = results(state["checked"])[pid]
        out["result"] = {
            "verdict": result["verdict"], "reasons": result["reasons"], "notes": result["notes"],
            "approved": result["verdict"] == "go" and result["key"] in state["approved"],
            "came_down": pid in state["had"] and result["verdict"] != "go",
            "recipe": fill(piece["recipe"], release.SHEETS[state["checked"]], result["reasons"])
            if result["verdict"] != "go" else None,
        }
    return out


def view(state: dict) -> dict:
    pieces = [piece_view(i, state) for i in SHEET_PIECES]
    out = {"selected": state["sheet"], "checked": state["checked"], "pieces": pieces,
           "sheets": {k: v for k, v in release.SHEETS.items()}, "summary": None, "scores": None,
           "to_approve": 0, "approved": 0}
    if state["checked"]:
        out["summary"] = sentence(state)
        out["scores"] = scores(state["checked"])
        out["to_approve"] = sum(p["result"]["verdict"] == "go" and not p["result"]["approved"] for p in pieces)
        out["approved"] = sum(p["result"]["approved"] for p in pieces)
        pieces.sort(key=lambda p: ORDER[p["result"]["verdict"]])
    return out


class Choice(BaseModel):
    sheet: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state_(request: Request, response: Response):
    return view(visitor(request, response))


@app.post("/api/check")
def check(choice: Choice, request: Request, response: Response):
    state = visitor(request, response)
    if choice.sheet not in release.SHEETS:
        return JSONResponse({"detail": "Choose one of the three product sheets."}, status_code=422)
    if state["checked"] and state["checked"] != choice.sheet:
        state["previous"] = state["checked"]
        # what stood approved before this change
        before = results(state["previous"])
        state["had"] = {i for i in SHEET_PIECES
                        if before[i]["verdict"] == "go" and before[i]["key"] in state["approved"]}
    state["sheet"] = state["checked"] = choice.sheet
    return view(state)


@app.post("/api/approve")
def approve(request: Request, response: Response):
    state = visitor(request, response)
    if not state["checked"]:
        return JSONResponse({"detail": "Check the pieces first."}, status_code=409)
    now = results(state["checked"])
    state["approved"] |= {now[i]["key"] for i in SHEET_PIECES if now[i]["verdict"] == "go"}
    return view(state)


@app.post("/api/reset")
def reset(request: Request, response: Response):
    state = visitor(request, response)
    state.clear()
    state.update(fresh())
    return view(state)


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


app.mount("/pictures", StaticFiles(directory=release.DATA / "pictures"), name="pictures")
app.mount("/web", StaticFiles(directory=WEB), name="web")


def main() -> None:
    import uvicorn

    for sheet in release.SHEETS:  # measured once, before the first visitor
        results(sheet)
        scores(sheet)
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    main()
