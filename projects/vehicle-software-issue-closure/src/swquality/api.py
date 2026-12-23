import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from swquality import data, rules

STATIC = Path(__file__).parent / "static"
MAX_RUNS = 30
app = FastAPI(title="Vehicle software issue closure")
lock = threading.Lock()
state = data.issues()


class Run(BaseModel):
    build: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    setup: str = Field(pattern=r"^(Bench|Vehicle)$")
    values: dict[str, float]


class Regression(BaseModel):
    name: str
    result: str = Field(pattern=r"^(pass|fail)$")


class Limitation(BaseModel):
    text: str = Field(min_length=15, max_length=300)


def find(issue_id):
    for issue in state:
        if issue["id"] == issue_id:
            return issue
    raise HTTPException(404, "No such issue")


def open_issue(issue_id):
    issue = find(issue_id)
    if issue["status"] == "Closed":
        raise HTTPException(409, "This issue is closed")
    return issue


def view():
    build = data.RELEASE["build"]
    return {
        "release": data.RELEASE,
        "readiness": rules.readiness(state, build),
        "metrics": rules.metrics(state, data.TODAY),
        "issues": [
            {**i, "gaps": [] if i["status"] == "Closed" else rules.closure_gaps(i, build),
             "can_accept": rules.can_accept(i),
             "runs": [{**r, "passes": rules.run_passes(i, r), "counts": r["build"] == build} for r in i["runs"]]}
            for i in state
        ],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/board")
def board():
    with lock:
        return view()


@app.post("/api/reset")
def reset():
    with lock:
        state[:] = data.issues()
        return view()


@app.post("/api/issues/{issue_id}/runs")
def add_run(issue_id: str, run: Run):
    with lock:
        issue = open_issue(issue_id)
        wanted = {c["id"] for c in issue["criteria"]}
        if not wanted or set(run.values) != wanted:
            raise HTTPException(422, "Give one measured value for each acceptance criterion")
        if len(issue["runs"]) >= MAX_RUNS:
            raise HTTPException(409, "Run limit reached. Reset the sample data")
        number = 1 + max((int(r["id"].split("-")[1]) for i in state for r in i["runs"]), default=0)
        issue["runs"].append({"id": f"RUN-{number}", "date": data.TODAY, **run.model_dump()})
        return view()


@app.post("/api/issues/{issue_id}/regression")
def add_regression(issue_id: str, body: Regression):
    with lock:
        issue = open_issue(issue_id)
        for check in issue["regression"]:
            if check["name"] == body.name:
                check["result"] = body.result
                return view()
        raise HTTPException(404, "No such regression check")


@app.post("/api/issues/{issue_id}/close")
def close(issue_id: str):
    with lock:
        issue = open_issue(issue_id)
        gaps = rules.closure_gaps(issue, data.RELEASE["build"])
        if gaps:
            raise HTTPException(409, "Closure refused: " + "; ".join(gaps))
        issue["status"], issue["limitation"] = "Closed", ""
        return view()


@app.post("/api/issues/{issue_id}/limitation")
def accept(issue_id: str, body: Limitation):
    with lock:
        issue = open_issue(issue_id)
        if not rules.can_accept(issue):
            raise HTTPException(409, "S1 and S2 issues cannot be accepted as a known limitation")
        if not issue["containment"]:
            raise HTTPException(409, "A known limitation needs a containment first")
        issue["limitation"] = body.text.strip()
        return view()


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
