import secrets
from functools import cache
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, mornings, store

STATIC = Path(__file__).parent / "static"


class Mail(BaseModel):
    late: Literal[2, 5, 10]


class Yes(BaseModel):
    proposal: str = Field(max_length=40)
    yes: Literal[True]


class ToolCall(BaseModel):
    tool: str = Field(max_length=40)


def create_app(db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    store.init(db_path)
    app = FastAPI(title="Late part, promised day")
    app.state.db_path = db_path

    def visitor(request: Request, response: Response):
        """The visitor's own copy of the order, made on the first request."""
        copy_id = request.cookies.get("copy", "")
        with store.connect(db_path) as db:
            if not store.copy_row(db, copy_id):
                copy_id = secrets.token_urlsafe(16)
                store.new_copy(db, copy_id)
                response.set_cookie("copy", copy_id, httponly=True, samesite="lax")
        return copy_id

    @app.exception_handler(store.Refused)
    def refused(_, error):
        return JSONResponse({"message": error.message}, status_code=error.status)

    score = cache(mornings.score)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/api/state")
    def state(copy_id: str = Depends(visitor)):
        with store.connect(db_path) as db:
            return store.state(db, copy_id)

    @app.post("/api/mail")
    def mail(body: Mail, copy_id: str = Depends(visitor)):
        with store.connect(db_path) as db:
            store.set_mail(db, copy_id, body.late)
            return store.state(db, copy_id)

    @app.post("/api/find")
    def find(copy_id: str = Depends(visitor)):
        with store.connect(db_path) as db:
            return {"proposal": store.propose(db, copy_id), "mornings": score()}

    @app.post("/api/yes")
    def yes(body: Yes, copy_id: str = Depends(visitor), if_match: str | None = Header(None, max_length=20)):
        if if_match is None:
            raise store.Refused(428, "A yes must say which version of the record it answers (If-Match).")
        with store.connect(db_path) as db:
            already = store.yes(db, copy_id, body.proposal, if_match.strip('"'))
            return {"already": already, "state": store.state(db, copy_id)}

    @app.post("/api/reset")
    def reset(copy_id: str = Depends(visitor)):
        with store.connect(db_path) as db:
            store.reset(db, copy_id)
            return store.state(db, copy_id)

    @app.get("/api/agent/tools")
    def tools():
        return {"tools": list(agent.TOOLS)}

    @app.post("/api/agent/tool")
    def tool(body: ToolCall, copy_id: str = Depends(visitor)):
        with store.connect(db_path) as db:
            return {"result": agent.call(db, copy_id, body.tool)}

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
