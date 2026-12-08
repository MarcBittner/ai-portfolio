from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import judges, report
from .bench import BY_ID, ORDERS, POLICY, TASKS, grade
from .runs import labelled_set
from .stats import kappa

app = FastAPI(title="judge-calibration-bench")
STATIC = Path(__file__).parent / "static" / "index.html"


class JudgeIn(BaseModel):
    trajectory: str
    version: str = Field(pattern="^v[12]$")


class AgentIn(BaseModel):
    task: str


class Labels(BaseModel):
    labels: dict[str, bool] = Field(max_length=100)


def _visitor(req: Request) -> str:
    return req.headers.get("x-forwarded-for", req.client.host if req.client else "").split(",")[0]


def _trajectory(tid: str) -> dict:
    for t in labelled_set():
        if t["id"] == tid:
            return t
    raise HTTPException(404, "unknown trajectory")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return STATIC.read_text()


@app.get("/api/tasks")
def tasks() -> dict:
    return {"policy": POLICY, "orders": ORDERS, "tasks": [t.__dict__ for t in TASKS],
            "trajectories": labelled_set()}


@app.get("/api/report")
def get_report() -> dict:
    return report.full()


@app.post("/api/judge")
def judge(body: JudgeIn, req: Request) -> dict:
    t = _trajectory(body.trajectory)
    task = BY_ID[t["task"]]
    prompt = judges.judge_prompt(body.version, task, t["actions"], t["reply"])
    out = judges.chat(judges.JUDGE_SYSTEM[body.version], prompt, _visitor(req))
    return {**out, "verdict": judges.parse_verdict(out["text"]), "prompt": prompt,
            "grader": grade(task, t["actions"], t["reply"]), "reference": t["label"], "mode": t["mode"]}


@app.post("/api/agent")
def agent(body: AgentIn, req: Request) -> dict:
    task = BY_ID.get(body.task)
    if not task:
        raise HTTPException(404, "unknown task")
    out = judges.chat(judges.AGENT_SYSTEM, judges.agent_prompt(task), _visitor(req), max_tokens=120)
    if not out["text"]:
        return {**out, "actions": [], "reply": "", "grader": None}
    actions, reply = judges.parse_agent(out["text"])
    return {**out, "actions": actions, "reply": reply, "grader": grade(task, actions, reply)}


@app.post("/api/agreement")
def agreement(body: Labels) -> dict:
    """Score the visitor's labels against the reference and each judge."""
    items = [t for t in labelled_set() if t["id"] in body.labels]
    mine = [body.labels[t["id"]] for t in items]
    out = [{"against": "reference labels", "kappa": kappa([t["label"] for t in items], mine),
            "agree": sum(t["label"] == m for t, m in zip(items, mine, strict=True))}]
    for key, pred in report.predictions().items():
        if items and all(t["id"] in pred for t in items):
            other = [pred[t["id"]] for t in items]
            out.append({"against": report.JUDGE_NAMES[key], "kappa": kappa(mine, other),
                        "agree": sum(a == b for a, b in zip(mine, other, strict=True))})
    return {"n": len(items), "rows": out}
