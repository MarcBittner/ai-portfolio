from importlib import resources
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .gate import check, deploy
from .rules import apply_fix
from .scenarios import SCENARIOS
from .terraform import TerraformError

app = FastAPI(title="AWS environment promotion gate")
PAGE = resources.files("envgate").joinpath("static/index.html").read_text()


class Change(BaseModel):
    terraform: str = Field(max_length=20_000)


class Fix(Change):
    finding: str = Field(max_length=200)


class Deploy(Change):
    environment: Literal["dev", "staging", "prod"]
    completed: list[Literal["dev", "staging", "prod"]] = []
    fail_health: bool = False


def _guard(call, *args):
    try:
        return call(*args)
    except TerraformError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE


@app.get("/api/scenarios")
def scenarios():
    return SCENARIOS


@app.post("/api/check")
def run_check(change: Change):
    return _guard(check, change.terraform)


@app.post("/api/fix")
def run_fix(request: Fix):
    return {"terraform": _guard(apply_fix, request.terraform, request.finding)}


@app.post("/api/deploy")
def run_deploy(request: Deploy):
    return _guard(deploy, request.terraform, request.environment, request.completed, request.fail_health)
