from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, gates, reports, standards, trials

app = FastAPI(title="AI delivery practice desk")
PAGE = Path(__file__).parent / "static" / "index.html"
state = data.seed()


class RuleEdit(BaseModel):
    text: str = Field(min_length=10, max_length=300)


class FileCheck(BaseModel):
    content: str = Field(max_length=8000)


class ItemEdit(BaseModel):
    spec: str | None = Field(default=None, max_length=2000)
    plan_approver: str | None = Field(default=None, max_length=60)
    reviewer: str | None = Field(default=None, max_length=60)
    tests: int | None = Field(default=None, ge=0, le=99)


class Weights(BaseModel):
    quality: int = Field(ge=0, le=100)
    time: int = Field(ge=0, le=100)
    cost: int = Field(ge=0, le=100)
    fit: int = Field(ge=0, le=100)


class Report(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    approver: str = Field(min_length=1, max_length=60)


def pick(table, key):
    if key not in state[table]:
        raise HTTPException(404, f"No such {table[:-1]}: {key}")
    return state[table][key]


def team_view(team):
    tool, path = standards.TOOLS[team["tool"]]
    result = standards.check(state["rules"], team["tool"], team["content"])
    return {**team, "tool_name": tool, "path": path, **result}


def candidate_views(weights):
    out = []
    for c in state["candidates"]:
        score, decision, reason = trials.decide(c, weights)
        out.append({**c, "score": score, "decision": decision, "reason": reason})
    return out


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/api/overview")
def overview():
    teams = [team_view(t) for t in state["teams"].values()]
    projects = [reports.view(p) for p in state["projects"].values()]
    total = lambda key: sum(p[key] for p in projects)
    return {
        "rules": list(state["rules"].values()),
        "teams": teams,
        "items": [gates.view(i) for i in state["items"].values()],
        "stages": gates.STAGES,
        "criteria": trials.CRITERIA,
        "weights": trials.DEFAULT_WEIGHTS,
        "candidates": candidate_views(trials.DEFAULT_WEIGHTS),
        "projects": projects,
        "tiles": {
            "on_standard": f"{sum(t['on_standard'] for t in teams)} of {len(teams)}",
            "dev_rate": reports.rate(total("devs_active"), total("devs")),
            "tpm_rate": reports.rate(total("tpms_active"), total("tpms")),
            "token_cost": total("token_cost"),
            "people_cost": total("people_cost"),
        },
    }


@app.put("/api/rules/{rule_id}")
def edit_rule(rule_id: str, edit: RuleEdit):
    rule = pick("rules", rule_id)
    text = " ".join(edit.text.split())
    if text != rule["text"]:
        rule.update(text=text, version=rule["version"] + 1)
    return rule


@app.post("/api/teams/{team_id}/check")
def check_file(team_id: str, body: FileCheck):
    team = pick("teams", team_id)
    team["content"] = body.content
    return team_view(team)


@app.post("/api/teams/{team_id}/generate")
def generate(team_id: str):
    team = pick("teams", team_id)
    team["content"] = standards.render(state["rules"], team["tool"])
    return team_view(team)


@app.post("/api/items/{item_id}/advance")
def advance(item_id: str, edit: ItemEdit):
    item = pick("items", item_id)
    item.update(edit.model_dump(exclude_none=True))
    moved = gates.advance(item)
    return {**gates.view(item), "moved": moved}


@app.post("/api/trials/decide")
def decide(weights: Weights):
    return candidate_views(weights.model_dump())


@app.get("/api/projects/{code}/draft")
def draft(code: str):
    return {"text": reports.status_draft(pick("projects", code))}


@app.post("/api/projects/{code}/approve")
def approve(code: str, report: Report):
    project = pick("projects", code)
    project["approved_report"] = {"text": report.text, "approver": report.approver.strip()}
    return project["approved_report"]


@app.post("/api/reset")
def reset():
    state.clear()
    state.update(data.seed())
    return {"status": "reset"}
