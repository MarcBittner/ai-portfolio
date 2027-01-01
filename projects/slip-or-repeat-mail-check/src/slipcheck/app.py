import os
import re
import secrets
import tempfile
from importlib import resources
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from slipcheck import cases, judge, record

COOKIE = "visitor"
Window = Literal[30, 90, 365]


class Work(BaseModel):
    window: Window


def create_app(path=None):
    path = Path(path or Path(tempfile.gettempdir()) / "slipcheck.sqlite")
    path.unlink(missing_ok=True)
    store = record.Store(path)
    app = FastAPI(title="Slip or repeat", docs_url=None, redoc_url=None, openapi_url=None)
    static = resources.files("slipcheck").joinpath("static", "index.html")
    main = judge.load_main()
    scores = {w: cases.score(w, store.practice(w)) for w in judge.WINDOWS}

    def visitor(request, response):
        value = request.cookies.get(COOKIE, "")
        if not re.fullmatch(r"[0-9a-f]{32}", value):
            value = secrets.token_hex(16)
            response.set_cookie(COOKIE, value, httponly=True, samesite="lax")
        return value

    def state(who):
        seen = store.visit(who)
        window = seen[0] if seen else 90
        view = store.view(who)
        result = judge.judge(main, window) if view else None
        return {
            "window": window,
            "result": result,
            "record": view,
            "audit": record.audit_answer(view["entries"], result) if view else None,
            "client": record.client_answer(view["entries"]) if view else None,
        }

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def page():
        return static.read_text(encoding="utf-8")

    @app.get("/api/start")
    def start(request: Request, response: Response):
        facts = judge.judge(main, 90)["facts"]
        alert = [
            f"Monday {facts['date']}, {facts['sent']}: a mail from {facts['sender']}, {facts['role']}",
            f"To {', '.join(facts['to'])}, with the file {facts['file']}",
            "The mail filter warned that the file holds social security numbers. It did not stop the mail.",
        ]
        return {"alert": alert, "scores": scores} | state(visitor(request, response))

    @app.post("/api/work")
    def work(body: Work, request: Request, response: Response):
        who = visitor(request, response)
        try:
            store.work(who, body.window)
        except record.Full:
            return JSONResponse({"detail": "The record is full. Press Reset sample data."}, status_code=409)
        return state(who)

    @app.post("/api/reset")
    def reset(request: Request, response: Response):
        who = visitor(request, response)
        store.reset(who)
        return state(who)

    @app.get("/api/record.zip")
    def download(request: Request):
        body = store.download(request.cookies.get(COOKIE, ""))
        if body is None:
            return JSONResponse({"detail": "Press Work this alert first."}, status_code=409)
        return Response(body, media_type="application/zip",
                        headers={"Content-Disposition": 'attachment; filename="case-1142-record.zip"'})

    @app.get("/api/cases")
    def practice(window: int = Query(90)):
        if window not in judge.WINDOWS:
            return JSONResponse({"detail": "window must be 30, 90 or 365"}, status_code=422)
        rows = store.practice(window)
        return {"cases": rows, "score": cases.score(window, rows)}

    return app


app = create_app(os.environ.get("SLIPCHECK_DB"))
