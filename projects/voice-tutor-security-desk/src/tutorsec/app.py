from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import model, prcheck, secrets, turn

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Voice tutor security desk")


class Turn(BaseModel):
    learner: Literal["lan", "marta", "kenji"]
    transcript: str = Field(min_length=1, max_length=600)
    tool: Literal["none", "get_my_progress", "get_recording", "grant_premium"] = "none"
    target: Literal["lan", "marta", "kenji"] = "lan"


class Change(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class Drill(BaseModel):
    secret: str
    leaked_use: bool = False
    done: list[str] = Field(default_factory=list, max_length=4)
    verified: list[str] = Field(default_factory=list, max_length=6)
    action: Literal["create", "deploy", "verify", "revoke"] | None = None


def known(secret_id: str) -> str:
    if secret_id not in {r[0] for r in secrets.ROWS}:
        raise HTTPException(404, "unknown credential")
    return secret_id


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/turn")
def run_turn(body: Turn, request: Request):
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    return turn.run_turn(
        body.learner, body.transcript, body.tool, body.target, lambda s, t: model.reply(s, t, visitor)
    )


@app.post("/api/check")
def check(body: Change):
    return prcheck.check(body.text)


@app.get("/api/secrets")
def inventory():
    return secrets.inventory()


@app.get("/api/secrets/{secret_id}/manifests")
def manifests(secret_id: str):
    return secrets.manifests(known(secret_id))


@app.post("/api/drill")
def drill(body: Drill):
    return secrets.drill(known(body.secret), body.leaked_use, body.done, body.verified, body.action)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
