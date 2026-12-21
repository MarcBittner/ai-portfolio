from collections import Counter, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm
from .data import CLIENT_SYSTEMS, PATIENT, SCENARIOS, VERSIONS
from .engine import ACCEPTS, EDGES, NODES, new_state, prompt, step
from .evaluate import ab, run_scenario, run_version
from .opportunities import rank

STATIC = Path(__file__).parent / "static"
LOG: deque = deque(maxlen=300)


class Rank(BaseModel):
    systems: list[str]


class Chat(BaseModel):
    session: str = Field(min_length=4, max_length=64)
    state: dict | None = None
    text: str = Field(default="", max_length=300)
    version: str = "v2"
    system_down: bool = False
    use_model: bool = True


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def valid_state(s: dict) -> bool:
    base = new_state()
    return (set(s) == set(base) and s["node"] in NODES + ["end"] and isinstance(s["offer"], list)
            and all(isinstance(i, int) and 1 <= i <= 5 for i in s["offer"]) and s["slot"] in (None, 1, 2, 3, 4, 5))


def create_app() -> FastAPI:
    app = FastAPI(title="hospital-ops-assistant-workbench", version=__version__)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "gateway": bool(llm.gateway_url())}

    @app.get("/api/context")
    def context() -> dict:
        return {"systems": CLIENT_SYSTEMS, "patient": {k: PATIENT[k] for k in ("first", "specialty", "referrer")},
                "ranking": rank(["ehr_scheduling", "sms", "crm"]), "scenarios": [{"id": s["id"], "name": s["name"], "say": s["say"]} for s in SCENARIOS],
                "versions": {k: v["label"] for k, v in VERSIONS.items()}}

    @app.post("/api/rank")
    def ranking(body: Rank) -> dict:
        return {"ranking": rank(body.systems)}

    @app.get("/api/flow")
    def flow() -> dict:
        return {"nodes": NODES + ["end"], "edges": [{"from": a, "to": b, "on": c} for a, b, c in EDGES], "accepts": ACCEPTS}

    @app.post("/api/chat")
    def chat(body: Chat, request: Request) -> dict:
        if body.version not in VERSIONS:
            raise HTTPException(422, "unknown version")
        if body.state is None:
            st = new_state(body.system_down)
            return {"state": st, "reply": prompt(st), "intent": "start", "from": "start", "to": "greet", "tools": [], "model": None}
        if not valid_state(body.state):
            raise HTTPException(422, "bad state")
        r = step(body.state, body.text, body.version, use_model=body.use_model, visitor=visitor(request))
        LOG.append({"node": r["from"], "intent": r["intent"], "text": body.text[:80], "outcome": r["state"]["outcome"]})
        return r

    @app.get("/api/eval/{version}")
    def evaluate(version: str) -> dict:
        if version not in VERSIONS:
            raise HTTPException(404, "unknown version")
        return run_version(version)

    @app.get("/api/scenario/{sid}/{version}")
    def scenario(sid: str, version: str) -> dict:
        sc = next((s for s in SCENARIOS if s["id"] == sid), None)
        if not sc or version not in VERSIONS:
            raise HTTPException(404, "unknown scenario or version")
        return run_scenario(sc, version)

    @app.get("/api/ab")
    def compare() -> dict:
        return ab()

    @app.get("/api/monitor")
    def monitor() -> dict:
        ev = list(LOG)
        unk = [e for e in ev if e["intent"] == "unknown"]
        return {"turns": len(ev), "intents": Counter(e["intent"] for e in ev), "outcomes": Counter(e["outcome"] for e in ev if e["outcome"]),
                "fallback_turns": len(unk), "recent_unknown": unk[-8:]}

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
