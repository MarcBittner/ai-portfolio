import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ai import ask_model, confirm
from .models import Call, ModelFinding, Rule
from .reading import NeedSpeaker, turns_of
from .sample import CALLS
from .verdict import check, week

MAX_BODY = 1_500_000
MAX_CALLS = 40
app = FastAPI(title="Booked meeting acceptance check")


class WeekIn(BaseModel):
    calls: list[Call] = Field(max_length=MAX_CALLS)
    rule: Rule = Rule()


class CheckIn(BaseModel):
    call: Call
    rule: Rule = Rule()


class RereadOut(BaseModel):
    source: str  # AI or rules
    label: str
    findings: list[ModelFinding] = []
    added: int = 0
    dropped: list[str] = []


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": "That is too much text for one request."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["loc"][-1] == "calls" and first["type"] == "too_long":
        return JSONResponse({"detail": f"This page checks up to {MAX_CALLS} meetings at a time. Remove one first."}, 422)
    field = str(first["loc"][-1]).replace("_", " ")
    return JSONResponse({"detail": f"Please check \"{field}\": {first['msg'].lower()}."}, 422)


@app.exception_handler(NeedSpeaker)
async def need_speaker(_: Request, e: NeedSpeaker):
    return JSONResponse({"detail": str(e), "speakers": e.names}, 422)


@app.exception_handler(ValueError)
async def unreadable(_: Request, e: ValueError):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"calls": CALLS, "rule": Rule(), "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/week")
def check_week(body: WeekIn):
    return week(body.calls, body.rule)


@app.post("/api/check")
def check_one(body: CheckIn):
    return check(body.call, body.rule)


@app.post("/api/reread")
def reread(body: CheckIn) -> RereadOut:
    turns = turns_of(body.call.transcript, body.call.rep_name)
    if not os.environ.get("LLM_GATEWAY_URL"):
        return RereadOut(source="rules", label="No model is connected. The rules' reading stands.")
    try:
        raw, label = ask_model(turns)
    except Exception:  # whatever goes wrong on the model's side, the visitor keeps the rules' reading
        return RereadOut(source="rules", label="The model did not give a usable answer. The rules' reading stands.")
    had = {(f.kind, f.turn) for f in body.call.ai}
    raw = [f for f in raw if (f.kind, f.turn) not in had]
    kept, dropped = confirm(raw, turns, body.call.call_date)
    return RereadOut(source="AI", label=label, added=len(kept), dropped=dropped,
                     findings=[ModelFinding(kind=f.kind, turn=f.turn, quote=f.quote) for f in kept])


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
