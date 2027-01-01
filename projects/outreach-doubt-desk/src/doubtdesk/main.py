"""HTTP layer. The visitor's browser holds the desk and sends it along, so the server keeps nothing."""

import json
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import draft
from .actions import Refused, act, pick, send
from .rules import view
from .sample import COLUMNS, workspace
from .tables import BadInput

MAX_BODY = 400_000
MAX_TEXT = 4000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Outreach doubt desk")


def problem(code: int, error: str, problems=(), **more) -> JSONResponse:
    return JSONResponse({"error": error, "problems": list(problems), **more}, code)


@app.exception_handler(BadInput)
async def bad_input(_, e: BadInput):
    return problem(422, "The data cannot be used yet.", e.problems)


@app.exception_handler(Refused)
async def refused(_, e: Refused):
    return problem(409, e.text, e.problems)


async def body(request: Request) -> dict:
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_BODY:
            raise TooLarge
    try:
        got = json.loads(data.decode())
        json.dumps(got, ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, RecursionError):
        raise BadInput(["The request is not readable JSON."]) from None
    if not isinstance(got, dict) or not isinstance(got.get("workspace"), dict):
        raise BadInput(["The request holds no desk."])
    return got


class TooLarge(Exception):
    pass


@app.exception_handler(TooLarge)
async def too_large(*_):
    return problem(413, f"The data is larger than {MAX_BODY // 1000} kB. Use fewer rows.")


def shown(ws: dict) -> dict:
    got = view(ws)
    for m in got["messages"]:
        m.pop("others", None)
    return got


def text_of(req: dict, key: str) -> str:
    got = req.get(key)
    if not isinstance(got, str) or len(got) > MAX_TEXT:
        raise BadInput([f"{key} must be a text of at most {MAX_TEXT} characters"])
    return got


def open_message(req: dict) -> dict:
    m = pick(view(req["workspace"])["messages"], id=text_of(req, "message"))
    if m["status"] != "send":
        raise Refused(f"There is no text for this message now: {m['why']}")
    return m


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    ws = workspace()
    return {"workspace": ws, "view": shown(ws), "columns": COLUMNS, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/view")
async def api_view(request: Request):
    req = await body(request)
    return {"view": await run_in_threadpool(shown, req["workspace"])}


@app.post("/api/act")
async def api_act(request: Request):
    req = await body(request)
    if not isinstance(req.get("action"), dict):
        raise BadInput(["The request holds no action."])

    def work():
        ws, note = act(req["workspace"], req["action"])
        return {"workspace": ws, "note": note, "view": shown(ws)}

    return await run_in_threadpool(work)


@app.post("/api/draft")
async def api_draft(request: Request):
    req = await body(request)
    return await run_in_threadpool(lambda: draft.write(open_message(req)))


@app.post("/api/check")
async def api_check(request: Request):
    req = await body(request)
    return {"faults": await run_in_threadpool(lambda: draft.faults(text_of(req, "text"), open_message(req)))}


@app.post("/api/send")
async def api_send(request: Request):
    req = await body(request)

    def work():
        args = [text_of(req, k) for k in ("message", "seen", "text")]
        try:
            ws, entry, again = send(req["workspace"], *args)
        except Refused as e:
            return problem(409, e.text, e.problems, view=shown(req["workspace"]))
        return {"workspace": ws, "entry": entry, "again": again, "view": shown(ws)}

    return await run_in_threadpool(work)


if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
