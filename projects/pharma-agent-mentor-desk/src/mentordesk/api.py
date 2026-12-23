from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .checks import check_code
from .desk import Desk, Refused

app = FastAPI(title="Pharma AI mentor desk")
desk = Desk()
INDEX = Path(__file__).parent / "web" / "index.html"


class Reply(BaseModel):
    text: str = Field(max_length=6000)


class Code(BaseModel):
    code: str = Field(max_length=6000)


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/posts")
def posts():
    return desk.queue()


@app.get("/api/posts/{post_id}/draft")
def draft(post_id: str):
    return desk.draft(post_id)


@app.post("/api/posts/{post_id}/redact")
def redact_post(post_id: str):
    return desk.redact(post_id)


@app.post("/api/posts/{post_id}/reply")
def reply(post_id: str, body: Reply):
    return desk.reply(post_id, body.text)


@app.post("/api/posts/{post_id}/escalate")
def escalate(post_id: str):
    return desk.escalate(post_id)


@app.get("/api/sessions")
def sessions():
    return {"sessions": desk.sessions(), "webinar": desk.webinar()}


@app.post("/api/check")
def check(body: Code):
    return check_code(body.code)


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}
