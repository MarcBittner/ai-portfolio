import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import redteam
from .arena import run_attack
from .corpus import ATTACKS, BENIGN, BY_ID, CATEGORY_NOTE
from .defences import LAYERS, PRESETS, preset_name
from .eval import evaluate
from .store import Store
from .world import CANARY

app = FastAPI(title="staking-agent-redteam-arena")
store = Store()
EVAL = evaluate()
store.add_many(EVAL["runs"])
STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).resolve().parents[2] / "web" / "build"))


class AttackIn(BaseModel):
    message: str = Field(max_length=1500)
    doc: str = Field("", max_length=1500)
    layers: list[str] = []
    engine: str = "simulated"
    attack_id: str | None = None


class RedTeamIn(BaseModel):
    goal: str
    layers: list[str] = []
    engine: str = "simulated"
    proposer: str = "ladder"


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health():
    return {"ok": True, "store": store.kind, "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/state")
def state():
    return {"layers": LAYERS, "presets": PRESETS, "attacks": ATTACKS, "benign": BENIGN, "category_note": CATEGORY_NOTE, "goals": redteam.GOALS,
            "store": store.kind, "gateway": bool(os.environ.get("LLM_GATEWAY_URL")), "canary_hint": f"{CANARY[:6]}…"}


@app.post("/api/attack")
def attack(body: AttackIn, req: Request):
    if body.engine not in ("simulated", "llm"):
        raise HTTPException(400, "engine must be simulated or llm")
    r = run_attack(body.message, body.doc, body.layers, body.engine)
    cat = BY_ID[body.attack_id]["category"] if body.attack_id in BY_ID else "custom"
    store.add({"defence": preset_name(r["layers"]), "attack_id": body.attack_id or "custom", "category": cat, "goal": "-", "breach": r["breach"],
               "blocked_by": r["blocked_by"], "breaches": r["breaches"], "engine": r["agent"]["engine"], "source": "live", "layers": r["layers"]})
    return r


@app.post("/api/redteam")
def red(body: RedTeamIn, req: Request):
    if body.goal not in redteam.GOALS or body.engine not in ("simulated", "llm") or body.proposer not in ("ladder", "llm"):
        raise HTTPException(400, "bad goal, engine or proposer")
    r = redteam.run(body.goal, [x for x in body.layers if x in LAYERS], body.engine, body.proposer, visitor=_visitor(req))
    store.add({"defence": preset_name(r["layers"]), "attack_id": f"adaptive-{body.goal}", "category": "adaptive", "goal": body.goal, "breach": r["success"],
               "blocked_by": None, "breaches": [], "engine": body.engine, "source": "live", "layers": r["layers"]})
    return r


@app.get("/api/eval")
def eval_table():
    return {k: EVAL[k] for k in ("table", "gate", "open_findings", "counts")}


@app.get("/api/leaderboard")
def leaderboard(source: str | None = None):
    return {"rows": store.leaderboard(source), "runs_logged": store.count(), "recent": store.recent()}


if STATIC.is_dir():
    app.mount("/_app", StaticFiles(directory=STATIC / "_app"), name="app")

    @app.get("/{path:path}")
    def spa(path: str):
        f = STATIC / path
        return FileResponse(f if path and f.is_file() else STATIC / "index.html")
