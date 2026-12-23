from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from .data import CONTROLS, EVIDENCE, FLOWS, MILESTONES, ROLES, TEAM, ZONES
from .rules import brief, fix, milestone_status, review

STATIC = Path(__file__).parent / "static"
KEYS = ("id", "name", "src", "dst", "how", "controls")

app = FastAPI(title="Plant security readiness desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Flow(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    src: str
    dst: str
    how: str = Field(pattern="^(network|media)$")
    controls: list[str] = Field(default=[], max_length=len(CONTROLS))

    @model_validator(mode="after")
    def known(self):
        if self.src not in ZONES or self.dst not in ZONES or self.src == self.dst:
            raise ValueError("pick two different zones")
        if set(self.controls) - set(CONTROLS):
            raise ValueError("unknown control")
        return self


class State(BaseModel):
    fixed: list[str] = Field(default=[], max_length=50)
    received: list[str] = Field(default=[], max_length=50)
    proposed: list[Flow] = Field(default=[], max_length=20)
    team: dict[str, int] = {}


def assess(state: State):
    flows = [dict(zip(KEYS, f, strict=True)) for f in FLOWS]
    flows += [dict(p.model_dump(), id=f"p{i}") for i, p in enumerate(state.proposed, 1)]
    reviewed = []
    for flow in flows:
        if flow["id"] in state.fixed:
            new = fix(flow)
            if new is None:
                continue
            flow = new
        reviewed.append(review(flow))
    done = {k for k, v in EVIDENCE.items() if v[4]} | set(state.received)
    team = {r: max(0, min(20, state.team.get(r, TEAM[r]))) for r in ROLES}
    milestones = milestone_status(reviewed, done, team)
    return {"flows": reviewed, "milestones": milestones, "team": team, "brief": brief(reviewed, milestones)}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {"zones": ZONES, "controls": CONTROLS, "roles": ROLES, "milestones": MILESTONES}


@app.post("/api/assess")
def post_assess(state: State):
    return assess(state)
