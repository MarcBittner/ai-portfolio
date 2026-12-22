import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from admission.gate import Desk, GateError

app = FastAPI(title="coding-agent-admission-gate")
desk = Desk()
lock = threading.Lock()
PAGE = Path(__file__).with_name("page.html").read_text()


class Model(BaseModel):
    model: str


class Answer(BaseModel):
    approve: bool
    approver: str = Field(max_length=40)


class Kill(BaseModel):
    on: bool


def act(fn, *args):
    with lock:
        try:
            fn(*args)
        except GateError as exc:
            raise HTTPException(409, str(exc)) from exc
        return desk.state()


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/state")
def state() -> dict:
    with lock:
        return desk.state()


@app.post("/api/reset")
def reset() -> dict:
    return act(desk.reset)


@app.post("/api/model")
def model(body: Model) -> dict:
    return act(desk.select_model, body.model)


@app.post("/api/eval")
def run_eval() -> dict:
    return act(desk.evaluate)


@app.post("/api/run")
def start() -> dict:
    return act(desk.start)


@app.post("/api/approval")
def approval(body: Answer) -> dict:
    return act(desk.answer, body.approve, body.approver)


@app.post("/api/kill")
def kill(body: Kill) -> dict:
    return act(desk.kill, body.on)


@app.get("/api/verify")
def check(tampered: bool = False) -> dict:
    with lock:
        try:
            return desk.verify(tampered)
        except GateError as exc:
            raise HTTPException(409, str(exc)) from exc


@app.get("/api/evidence")
def evidence() -> JSONResponse:
    with lock:
        return JSONResponse(desk.ledger.export(), headers={"Content-Disposition": "attachment; filename=evidence.json"})
