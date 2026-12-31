from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, gate

HERE = Path(__file__).parent
app = FastAPI(title="Loan document release gate")


class Decision(BaseModel):
    verdict: str = Field("", max_length=10)
    by: str = Field("", max_length=60)


class State(BaseModel):
    release: str = Field(max_length=20)
    date: str = Field("", pattern=r"^$|^\d{4}-\d{2}-\d{2}$")
    promoted: list[str] = Field(default_factory=list, max_length=5)
    synced: list[str] = Field(default_factory=list, max_length=5)
    decisions: dict[str, Decision] = Field(default_factory=dict, max_length=40)
    approvals: dict[str, str] = Field(default_factory=dict, max_length=10)
    hotfix_reason: str = Field("", max_length=200)
    rollback_tested: bool = False
    rolled_back: bool = False


class Promotion(BaseModel):
    state: State
    target: str = Field(max_length=30)


def known(state: State) -> dict:
    if state.release not in data.RELEASES:
        raise HTTPException(422, f"release: unknown release {state.release}")
    if state.date:
        try:
            gate.blackout(state.date)
        except ValueError:
            raise HTTPException(422, f"date: {state.date} is not a date") from None
    return state.model_dump()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/releases")
def releases():
    return {
        "releases": [
            {"id": rid, **{k: r[k] for k in ("title", "date", "tickets", "it", "versions")},
             "findings": gate.compare(rid), "approvers": gate.approvers(rid), "conflicts": gate.conflicts(rid)}
            for rid, r in data.RELEASES.items()
        ],
        "blackouts": data.BLACKOUTS,
        "envs": data.ENVS,
        "loans": data.LOANS,
    }


@app.post("/api/status")
def status(state: State):
    s = known(state)
    return {
        "next": {env: gate.blockers(s, env) for env in data.ENVS if env not in s["promoted"]},
        "blackout": gate.blackout(s["date"] or data.RELEASES[s["release"]]["date"]),
        **gate.environments(s),
    }


@app.post("/api/promote")
def promote(body: Promotion):
    s = known(body.state)
    try:
        return gate.promote(s, body.target)
    except ValueError as e:
        raise HTTPException(422, f"target: {e}") from None


@app.post("/api/runbook")
def runbook(state: State):
    return {"text": gate.runbook(known(state))}


@app.get("/api/tooling")
def tooling():
    return {p.name: p.read_text() for p in sorted((HERE / "ops").iterdir())}
