import json
import os
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import crm, desk, reader, score
from .desk import Desk, Refused

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MODEL_CALLS_PER_HOUR = int(os.environ.get("MODEL_CALLS_PER_HOUR", "200"))
clients: dict[str, httpx.Client] = {}
model_calls: deque[float] = deque()
testing = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    desk.init()
    yield


app = FastAPI(title="Sales call CRM agent", lifespan=lifespan)
app.mount("/crm", crm.app)


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused) -> JSONResponse:
    return JSONResponse({"message": e.message}, e.status)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    err = e.errors()[0]
    name = str(err["loc"][-1]).replace("_", " ")
    return JSONResponse({"message": f"Check “{name}”: {err['msg'][:120]}."}, 422)


def current(request: Request, x_workspace: str = Header("")) -> Desk:
    if not desk.valid_workspace(x_workspace):
        raise Refused(422, "This page has no workspace. Load it again.")
    url = os.environ.get("CRM_URL") or f"http://127.0.0.1:{(request.scope.get('server') or ('', 8080))[1]}/crm"
    if url not in clients:
        clients[url] = httpx.Client(base_url=url, trust_env=False, headers={"authorization": f"Bearer {crm.TOKEN}"})
    return Desk(x_workspace, clients[url])


def spend(n: int) -> bool:
    """Room for n more model calls this hour?"""
    now = time.time()
    while model_calls and model_calls[0] < now - 3600:
        model_calls.popleft()
    if len(model_calls) + n > MODEL_CALLS_PER_HOUR:
        return False
    model_calls.extend([now] * n)
    return True


class Run(BaseModel):
    call_id: str = Field(max_length=40)
    use_model: bool = True


class Decision(BaseModel):
    action: Literal["approve", "reject"]
    value: str = Field(default="", max_length=200)
    title: str = Field(default="", max_length=200)


class Save(BaseModel):
    call_id: str = Field(max_length=40)
    lose_answer: bool = False


class Edit(BaseModel):
    call_id: str = Field(max_length=40)
    deal: Literal["D-101", "D-102", "D-103"]
    field: Literal["email_permission", "close_date", "competitor", "amount", "stage"]
    value: str = Field(max_length=200)


class Rules(BaseModel):
    call_id: str = Field(default="", max_length=40)
    min_right: int = Field(ge=50, le=100)
    min_cases: int = Field(ge=1, le=50)


class OwnCall(BaseModel):
    title: str = Field(default="", max_length=80)
    date: str = Field(max_length=20)
    deal: str = Field(max_length=10)
    ours: str = Field(max_length=200)
    text: str = Field(max_length=20000)


@app.get("/health")
def health() -> dict:
    with closing(desk.connect()) as c:
        c.execute("SELECT 1 FROM workspaces LIMIT 1")
    return {"status": "ok"}


@app.get("/api/state")
def state(call: str = "", d: Desk = Depends(current)) -> dict:
    return d.state(call)


@app.post("/api/run")
def run(body: Run, d: Desk = Depends(current)) -> dict:
    if body.use_model and reader.configured() and not spend(1):
        raise Refused(422, "The model's calls for this hour are used up. “Read with plain rules” still works.")
    d.run(body.call_id, body.use_model)
    return d.state(body.call_id)


@app.post("/api/changes/{change_id}/decide")
def decide(change_id: int, body: Decision, d: Desk = Depends(current)) -> dict:
    return d.state(d.decide(change_id, body.action, body.value, body.title))


@app.post("/api/changes/{change_id}/undo")
def undo(change_id: int, d: Desk = Depends(current)) -> dict:
    return d.state(d.undo(change_id))


@app.post("/api/save")
def save(body: Save, d: Desk = Depends(current)) -> dict:
    d.save(body.call_id, body.lose_answer)
    return d.state(body.call_id)


@app.post("/api/record")
def record(body: Edit, d: Desk = Depends(current)) -> dict:
    d.edit_record(body.deal, body.field, body.value)
    return d.state(body.call_id)


@app.post("/api/rules")
def rules(body: Rules, d: Desk = Depends(current)) -> dict:
    d.set_rules(body.min_right, body.min_cases)
    return d.state(body.call_id)


@app.post("/api/calls", status_code=201)
def own_call(body: OwnCall, d: Desk = Depends(current)) -> dict:
    return d.state(d.add_call(body.title, body.date, body.deal, body.ours, body.text))


@app.post("/api/reset")
def reset(d: Desk = Depends(current)) -> dict:
    d.reset()
    return d.state()


@app.post("/api/test-model")
def test_model(call: str = "", d: Desk = Depends(current)) -> dict:
    """Runs the model over the past calls. The result belongs to the model, so all visitors share it."""
    if not reader.configured():
        raise Refused(409, "No language model is connected, so there is nothing to test.")
    if not testing.acquire(blocking=False):
        raise Refused(409, "The model is being tested right now. Load the page again in a minute.")
    try:
        if not spend(len(score.PAST)):
            raise Refused(422, "The model's calls for this hour are used up. Try again later.")
        with ThreadPoolExecutor(8) as pool:
            jobs = [pool.submit(reader.by_model, c, 20) for c in score.PAST]
        try:
            answers = [j.result() for j in jobs]
        except reader.NoModel as e:
            raise Refused(424, f"{e}, so the test is not complete and does not count.") from e
        body = score.score([(c, a[0]) for c, a in zip(score.PAST, answers, strict=True)]) | {"name": answers[0][1]}
        with closing(desk.connect()) as c:
            c.execute("INSERT OR REPLACE INTO model_score VALUES (1,?,?)",
                      (datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), json.dumps(body)))
    finally:
        testing.release()
    return d.state(call)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
