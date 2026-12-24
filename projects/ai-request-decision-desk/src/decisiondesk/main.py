import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .models import Plan, Portfolio
from .reading import read_mail
from .rules import packet, plan
from .steps import Invalid, Refused, read_log, step

HERE = Path(__file__).parent
MAX_BODY = 1_500_000
app = FastAPI(title="AI request decision desk")


class StepIn(BaseModel):
    portfolio: Portfolio
    id: str = Field(max_length=60)
    action: Literal["send", "approve", "return", "start", "close", "reopen"]
    who: str = Field(default="", max_length=60)
    note: str = Field(default="", max_length=400)


class MailIn(BaseModel):
    text: Annotated[str, Field(max_length=8_000)]


class LogIn(BaseModel):
    csv: Annotated[str, Field(max_length=200_000)]


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = 0
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return JSONResponse({"detail": "That is too much text at once."}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_, exc: RequestValidationError):
    e = exc.errors()[0]
    where = [str(x).replace("_", " ") for x in e["loc"] if isinstance(x, str) and x not in ("body", "portfolio", "items")]
    says = e["msg"].removeprefix("Value error, ").replace("Input should be", "it has to be").replace("List should", "the list should")
    return JSONResponse({"detail": f"Check {where[-1] if where else 'the input'}: {says}."},
                        422)


@app.exception_handler(Refused)
async def refused(_, exc: Refused):
    return JSONResponse({"detail": str(exc)}, 409)


@app.exception_handler(Invalid)
async def invalid(_, exc: Invalid):
    return JSONResponse({"detail": str(exc)}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return json.loads((HERE / "sample.json").read_text())


@app.post("/api/plan")
def make_plan(p: Portfolio) -> Plan:
    return plan(p)


@app.post("/api/step")
def take_step(s: StepIn):
    after = step(s.portfolio, s.id, s.action, s.who, s.note)
    return {"portfolio": after, "plan": plan(after)}


@app.post("/api/packet")
def make_packet(p: Portfolio):
    if not any(i.kind == "request" and i.sent for i in p.items):
        raise HTTPException(409, "Nothing has been sent to the committees yet.")
    return {"text": packet(p, plan(p))}


@app.post("/api/mail")
def mail(m: MailIn):
    if not m.text.strip():
        raise HTTPException(422, "Paste the mail first.")
    return read_mail(m.text)


@app.post("/api/log")
def log(x: LogIn):
    return {"rows": read_log(x.csv)}


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"))
