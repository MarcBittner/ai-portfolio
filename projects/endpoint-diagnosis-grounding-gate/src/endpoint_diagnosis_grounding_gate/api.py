from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from . import core
from .data import DEVICES, RELEASES

app = FastAPI(title="Endpoint diagnosis grounding gate")
INDEX = Path(__file__).parent / "static" / "index.html"


class DiagnoseIn(BaseModel):
    device_id: str = Field(max_length=40)
    question: str = Field(max_length=300)
    release: str = "v2-grounded"


class ActIn(BaseModel):
    device_id: str = Field(max_length=40)
    action: str = Field(max_length=40)
    approvers: list[str] = Field(default_factory=list, max_length=5)
    evidence: list[str] = Field(default_factory=list, max_length=10)


@app.get("/health")
def health():
    return {"status": "ok", "devices": len(DEVICES), "releases": len(RELEASES)}


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX.read_text(encoding="utf-8")


@app.get("/api/devices")
def devices():
    return [dict(id=i, **d) for i, d in DEVICES.items()]


@app.post("/api/diagnose")
def diagnose(body: DiagnoseIn):
    try:
        return core.diagnose(body.device_id, body.question, body.release)
    except KeyError as e:
        raise HTTPException(404, f"unknown release: {e.args[0]}") from e


@app.post("/api/act")
def act(body: ActIn):
    try:
        code, res = core.act(body.device_id, body.action, body.approvers, body.evidence)
    except KeyError as e:
        raise HTTPException(404, f"unknown device: {e.args[0]}") from e
    return JSONResponse(res, status_code=code)


@app.get("/api/audit")
def audit():
    return dict(entries=core.AUDIT.entries[-50:], chain=core.AUDIT.verify())


@app.get("/api/eval")
def eval_():
    return core.evaluate_all()
