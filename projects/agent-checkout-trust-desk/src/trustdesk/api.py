import pathlib
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import token as tok
from .cases import CASES, run_case, suite
from .decide import DEPENDENCIES, decide
from .records import RUNTIMES, records

app = FastAPI(title="Agent checkout trust desk")
STATIC = pathlib.Path(__file__).parent / "static"
Dependency = Literal["keys", "replay", "risk", "loyalty"]
CaseName = Literal[tuple(CASES)]


class Settings(BaseModel):
    policy: dict[Dependency, Literal["open", "closed"]] = Field(default_factory=dict)
    down: list[Dependency] = Field(default_factory=list, max_length=4)


class Order(BaseModel):
    amount: float = Field(gt=0, le=1_000_000, allow_inf_nan=False)
    gift_card: bool = False
    new_address: bool = False
    product_note: str = Field(default="", max_length=200)


class Checkout(Settings):
    case: CaseName
    order: Order


class Own(Settings):
    token: str = Field(max_length=4000)
    session: str = Field(max_length=40)
    order: Order


class Records(Settings):
    runtime: Literal["messages_api", "agent_sdk", "managed_agents"]


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/.well-known/jwks.json")
def keys():
    return tok.jwks()


@app.get("/api/setup")
def setup():
    return {
        "cases": {k: {"label": v[0], "about": v[1], "order": v[2]} for k, v in CASES.items()},
        "dependencies": DEPENDENCIES,
        "runtimes": RUNTIMES,
    }


@app.post("/api/checkout")
def checkout(req: Checkout):
    return run_case(req.case, req.order.model_dump(), req.policy, req.down)


@app.post("/api/verify")
def verify_own(req: Own):
    return decide(req.token.strip(), req.order.model_dump(), req.session, req.policy, req.down, set())


@app.post("/api/suite")
def run_suite(req: Settings):
    return suite(req.policy, req.down)


@app.post("/api/records")
def decision_records(req: Records):
    return {"text": records(req.runtime, req.policy)}
