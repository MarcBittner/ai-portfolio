from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, model_validator

from .experiment import readout, simulate
from .ranker import SIGNALS, WHY, evaluate, rank
from .world import GAMES, PLAYERS, WEEKS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="ranking-experiment-desk", docs_url=None, redoc_url=None)
_BY_ID = {p["id"]: p for p in PLAYERS}


class Mix(BaseModel):
    popular: float = Field(1, ge=0, le=1)
    played_together: float = Field(0, ge=0, le=1)
    taste: float = Field(0, ge=0, le=1)
    trending: float = Field(0, ge=0, le=1)

    def weights(self):
        return tuple(getattr(self, s) for s in SIGNALS)


class PlayerIn(Mix):
    player: str = Field(max_length=8)


class SimulateIn(Mix):
    users: int = Field(8000, ge=200, le=40000)
    logging_fault: bool = False


class CountsIn(BaseModel):
    users_a: int = Field(ge=1, le=100_000_000)
    hits_a: int = Field(ge=0)
    users_b: int = Field(ge=1, le=100_000_000)
    hits_b: int = Field(ge=0)
    share_b: float = Field(0.5, gt=0.01, lt=0.99)
    smallest: float = Field(0.02, ge=0.001, le=0.5)

    @model_validator(mode="after")
    def _hits_within_users(self):
        for arm in "ab":
            if getattr(self, f"hits_{arm}") > getattr(self, f"users_{arm}"):
                raise ValueError(f"hits_{arm} cannot be larger than users_{arm}")
        return self


def _error(text, status):
    return JSONResponse({"error": text}, status_code=status)


@app.exception_handler(RequestValidationError)
async def _invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = first["loc"][-1]
    msg = first["msg"].removeprefix("Value error, ")
    return _error(msg if field == "body" else f"{field}: {msg}", 422)


@app.middleware("http")
async def _limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return _error("body: too large", 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


def _shortlist():
    """A few of each kind, so the new and the limited players are in the list."""
    picked = PLAYERS[:40] + [p for p in PLAYERS if p["segment"] == "new"][:8] + [p for p in PLAYERS if p["play_limit"]][:4]
    return list({p["id"]: p for p in picked}.values())


@app.get("/api/setup")
def setup():
    return {"signals": SIGNALS, "players": [{"id": p["id"], "segment": p["segment"], "play_limit": p["play_limit"]} for p in _shortlist()], "games": len(GAMES)}


@app.post("/api/evaluate")
def api_evaluate(mix: Mix):
    return evaluate(mix.weights())


@app.post("/api/player")
def api_player(body: PlayerIn):
    p = _BY_ID.get(body.player)
    if p is None:
        return _error("player: unknown", 404)
    history = [{"week": w, "game": GAMES[g]["name"], "about": f"{GAMES[g]['kind']}, {GAMES[g]['theme']}"} for w, g in p["plays"] if w < WEEKS]
    base = {"player": p["id"], "segment": p["segment"], "history": history}
    # checked in code, before any score is looked at
    if p["play_limit"]:
        return {**base, "list": [], "held": "This player has set a play limit, so no promotional list is shown."}
    items = [{"game": GAMES[g]["name"], "about": f"{GAMES[g]['kind']}, {GAMES[g]['theme']}", "score": round(s, 3), "why": WHY[why]} for g, s, why in rank(p, body.weights())[:5]]
    return {**base, "list": items, "held": None}


@app.post("/api/simulate")
def api_simulate(body: SimulateIn):
    counts = simulate(body.weights(), body.users, lose_in_b=0.35 if body.logging_fault else 0.0)
    return {"counts": counts, "result": readout(**counts)}


@app.post("/api/readout")
def api_readout(body: CountsIn):
    return {"result": readout(**body.model_dump())}
