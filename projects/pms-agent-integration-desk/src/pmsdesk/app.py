from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .agent import handle
from .evals import evaluate

app = FastAPI(title="PMS agent integration desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Ask(BaseModel):
    message: str = Field(min_length=1, max_length=400)
    vendor: Literal["harborstay", "innledger"] = "harborstay"
    fault: Literal["none", "flaky", "lost_reply", "down"] = "none"
    safe: bool = True
    use_model: bool = True
    latest_auto_hour: int = Field(14, ge=10, le=20)
    max_auto_fee: int = Field(40, ge=0, le=200)


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/handle")
def run(a: Ask):
    controls = {"latest_auto_hour": a.latest_auto_hour, "max_auto_fee": a.max_auto_fee}
    return handle(a.message, a.vendor, a.fault, a.safe, a.use_model, controls)


@app.get("/api/eval")
def eval_report():
    return evaluate()
