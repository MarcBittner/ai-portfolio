import json
import pathlib
import threading

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import check

HERE = pathlib.Path(__file__).resolve().parent
AGENT = json.loads((HERE / "data/agent.json").read_text())
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_one_at_a_time = threading.Lock()


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pr: str = Field(max_length=40)
    fixed: bool = False
    approved: bool = False


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {
        "prs": [{"id": k, **v} for k, v in check.PRS.items()],
        "agent": {"model": AGENT["model"], "made": AGENT["made"]},
        "policy": check.POLICY.read_text(),
    }


@app.post("/api/check")
def run(ask: Ask):
    if ask.pr not in check.PRS:
        raise HTTPException(404, "no such change")
    # One opa process at a time keeps the memory flat.
    with _one_at_a_time:
        try:
            result = check.review(ask.pr, ask.fixed, ask.approved)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
    result["comment"] = AGENT["comments"][ask.pr]
    return result


@app.get("/")
def index():
    return FileResponse(HERE / "static/index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
