import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import data
from .demo import run_demo
from .grader import grade_fellow
from .review import apply_fixes, lesson_review, sprint_review

app = FastAPI(title="AI bootcamp sprint desk")
LESSONS = copy.deepcopy(data.LESSONS)
SUBMISSIONS = {f[0]: {"code": f[2], "note": f[3]} for t in data.TEAMS for f in t["fellows"]}
NAMES = {f[0]: f[1] for t in data.TEAMS for f in t["fellows"]}


class Query(BaseModel):
    query: str


class Submission(BaseModel):
    code: str
    note: str = ""


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sprints")
def sprints():
    return [sprint_review(s["id"], LESSONS) for s in data.SPRINTS if any(le["sprint"] == s["id"] for le in LESSONS)]


@app.post("/api/lessons/{lesson_id}/fix")
def fix(lesson_id: str):
    lesson = next((le for le in LESSONS if le["id"] == lesson_id), None)
    if not lesson:
        raise HTTPException(404, "unknown lesson")
    return {"fixed": apply_fixes(lesson), "review": lesson_review(lesson)}


@app.post("/api/demo")
def demo(q: Query):
    if not q.query.strip():
        raise HTTPException(422, "empty query")
    return run_demo(q.query)


def _team(t):
    fellows = [grade_fellow(fid, NAMES[fid], SUBMISSIONS[fid]["code"], SUBMISSIONS[fid]["note"]) for fid, *_ in t["fellows"]]
    return {"id": t["id"], "name": t["name"], "use_case": t["use_case"], "fellows": fellows,
            "behind": sum(f["behind"] for f in fellows)}


@app.get("/api/teams")
def teams():
    return [_team(t) for t in data.TEAMS]


@app.get("/api/fellows/{fid}/submission")
def get_submission(fid: str):
    if fid not in SUBMISSIONS:
        raise HTTPException(404, "unknown fellow")
    return {"id": fid, "name": NAMES[fid], **SUBMISSIONS[fid]}


@app.post("/api/fellows/{fid}/submission")
def submit(fid: str, s: Submission):
    if fid not in SUBMISSIONS:
        raise HTTPException(404, "unknown fellow")
    SUBMISSIONS[fid] = {"code": s.code, "note": s.note}
    return grade_fellow(fid, NAMES[fid], s.code, s.note)


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "index.html").read_text()
