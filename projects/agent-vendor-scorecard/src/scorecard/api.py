import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from . import engine, judges
from .categories import AGENT_NAMES, CATEGORIES

app = FastAPI(title="agent-vendor-scorecard")
STATIC = Path(__file__).parent / "static" / "index.html"


class LiveIn(BaseModel):
    category: str
    agent: str
    task: str


def _category(cid: str) -> dict:
    if cid not in CATEGORIES:
        raise HTTPException(404, "unknown category")
    return CATEGORIES[cid]


def _task(c: dict, tid: str) -> dict:
    for t in c["tasks"]:
        if t["id"] == tid:
            return t
    raise HTTPException(404, "unknown task")


def _check(c: dict, judge: str, skip: str) -> None:
    if judge not in engine.JUDGES:
        raise HTTPException(404, "unknown judge")
    if skip and skip not in {r["id"] for r in c["rules"]}:
        raise HTTPException(404, "unknown rule")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return STATIC.read_text()


@app.get("/api/categories")
def categories() -> list[dict]:
    return [{"id": c["id"], "name": c["name"], "rules": c["rules"], "tasks": c["tasks"]}
            for c in CATEGORIES.values()]


@app.get("/api/scorecard/{cid}")
def scorecard(cid: str) -> dict:
    _category(cid)
    return {**engine.scorecard(cid), "calibration": engine.calibration(),
            "judge_model": judges.recorded()["model"]}


@app.get("/api/run/{cid}/{tid}")
def runs(cid: str, tid: str) -> dict:
    c = _category(cid)
    t = _task(c, tid)
    saved = judges.recorded()["verdicts"]
    out = []
    for agent in c["agents"]:
        r = engine.evaluate(c, agent, t)
        r["judge_text"] = saved.get(r["key"], {}).get(engine.DEFAULT_JUDGE, {}).get("text", "")
        out.append({"agent": agent, "name": AGENT_NAMES[agent], **r})
    return {"task": t, "runs": out}


@app.get("/api/publish-check/{cid}")
def publish_check(cid: str, judge: str = engine.DEFAULT_JUDGE, skip: str = "") -> dict:
    _check(_category(cid), judge, skip)
    return engine.publish_check(cid, judge, skip)


@app.get("/api/report/{cid}")
def report(cid: str) -> Response:
    _category(cid)
    return Response(json.dumps(engine.report(cid), indent=1), media_type="application/json",
                    headers={"content-disposition": f'attachment; filename="scorecard-{cid}.json"'})


@app.post("/api/judge")
def live_judge(body: LiveIn, req: Request) -> dict:
    c = _category(body.category)
    t = _task(c, body.task)
    if body.agent not in c["agents"]:
        raise HTTPException(404, "unknown agent")
    trace = engine.run(c, body.agent, t["id"])
    prompt = judges.prompt_for("rubric", t, engine.actions(trace), engine.reply(trace))
    visitor = req.headers.get("x-forwarded-for", req.client.host if req.client else "").split(",")[0]
    out = judges.chat(judges.SYSTEM["rubric"], prompt, visitor)
    return {**out, "verdict": judges.parse_verdict(out["text"]), "prompt": prompt}
