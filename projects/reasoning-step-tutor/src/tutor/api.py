from __future__ import annotations

import time
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import auth, hints, obs
from .checker import MISCONCEPTIONS, analyze
from .problems import BY_ID, PROBLEMS, SKILLS
from .store import Store

STATIC = Path(__file__).with_name("static")
app = FastAPI(title="reasoning-step-tutor")
store = Store()

SEED = [
    ("Priya", "partial_distribution", False, ["distribution"]),
    ("Priya", "partial_distribution", False, ["distribution"]),
    ("Priya", None, True, ["distribution", "like_terms", "inverse_ops"]),
    ("Jonas", "move_no_flip", False, ["inverse_ops"]),
    ("Jonas", "move_no_flip", False, ["inverse_ops"]),
    ("Jonas", "move_no_flip", False, ["inverse_ops"]),
    ("Mei", None, True, ["inverse_ops", "division"]),
    ("Mei", None, True, ["distribution", "like_terms", "inverse_ops"]),
]


def seed() -> None:
    for learner, m, solved, skills in SEED:
        outcomes = {skills[0]: False} if m else dict.fromkeys(skills, True)
        store.publish("attempts", learner, {"problem": "seed", "misconception": m,
                                            "solved": solved, "outcomes": outcomes})
    store.drain()


seed()


class Ident(BaseModel):
    name: str
    role: str


def who(authorization: str | None = Header(default=None)) -> tuple[str, str]:
    ident = auth.verify((authorization or "").removeprefix("Bearer ").strip())
    if ident is None:
        raise HTTPException(401, "sign in first")
    return ident


def require(action: str):
    def dep(ident: tuple[str, str] = Depends(who)) -> tuple[str, str]:
        if not auth.allowed(ident[1], action):
            obs.count("denied", role=ident[1], action=action)
            raise HTTPException(403, f"role '{ident[1]}' may not do '{action}'")
        return ident
    return dep


@app.middleware("http")
async def timing(request: Request, call_next):
    t = time.perf_counter()
    resp = await call_next(request)
    obs.observe(request.url.path if not request.url.path.startswith("/api/problems/") else "/api/problems/*",
                time.perf_counter() - t)
    return resp


@app.get("/health")
def health():
    return {"ok": True, "schema": store.version, "events": store.head()}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return obs.render()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/login")
def login(body: Ident):
    try:
        return {"token": auth.issue(body.name, body.role), "name": body.name, "role": body.role}
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/problems")
def problems(_: tuple[str, str] = Depends(require("problems"))):
    return {"problems": [{k: p[k] for k in ("id", "text", "skills", "samples")} for p in PROBLEMS],
            "skills": SKILLS}


class CheckBody(BaseModel):
    problem_id: str
    steps: list[str] = Field(max_length=12)
    use_model: bool = True


def recommend(mastery: dict[str, float], current: str) -> dict | None:
    scores = {s: mastery.get(s, 0.5) for s in SKILLS if s != "arithmetic"}
    for skill, _ in sorted(scores.items(), key=lambda kv: kv[1]):
        for p in PROBLEMS:
            if skill in p["skills"] and p["id"] != current:
                return {"problem_id": p["id"], "because": f"your weakest skill is {SKILLS[skill]}"}
    return None


@app.post("/api/check")
def check(body: CheckBody, request: Request, ident: tuple[str, str] = Depends(require("check"))):
    name, _ = ident
    problem = BY_ID.get(body.problem_id)
    if problem is None:
        raise HTTPException(404, "unknown problem")
    if any(len(s) > 80 for s in body.steps):
        raise HTTPException(422, "lines are limited to 80 characters")
    tr = obs.Trace()
    with tr.span("verify_steps"):
        res = analyze(problem["text"], body.steps)
    obs.count("checks", problem=problem["id"], result="solved" if res["solved"] else "error" if res["first_error"] else "unfinished")
    hint = None
    err = res["first_error"]
    if err:
        obs.count("misconception", kind=err["misconception"] or "unreadable")
        idx = err["n"] - 2
        prev = problem["text"] if idx < 0 else [s for s in body.steps if s.strip()][idx]
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "") + name
        with tr.span("hint"):
            hint = hints.make_hint(problem["text"], prev, err["text"], err["misconception"] or "unreadable",
                                   MISCONCEPTIONS.get(err["misconception"], ("", "wrote a line that could not be read"))[1],
                                   res["solution"], visitor, body.use_model)
        obs.count("hint", source=hint["source"], tier=hint["tier"] or "none")
    outcomes = {}
    if err and err["skill"]:
        outcomes = {err["skill"]: False}
    elif res["solved"]:
        outcomes = dict.fromkeys(problem["skills"], True)
    with tr.span("publish_event"):
        off = store.publish("attempts", name, {"problem": problem["id"], "misconception": err["misconception"] if err else None,
                                               "solved": res["solved"], "outcomes": outcomes})
    with tr.span("consumers"):
        store.drain()
    mastery = store.mastery(name)
    return {**res, "hint": hint, "event_offset": off, "mastery": mastery,
            "next": recommend(mastery, problem["id"]) if res["solved"] else None,
            "trace": tr.spans}


@app.get("/api/me")
def me(ident: tuple[str, str] = Depends(require("me"))):
    name, _ = ident
    m = store.mastery(name)
    return {"name": name, "mastery": m, "attempts": store.attempts(name),
            "misconceptions": store.misconceptions(name), "solved": store.solved(name),
            "skills": SKILLS}


@app.get("/api/class")
def class_board(_: tuple[str, str] = Depends(require("class"))):
    rows = []
    for ln in store.learners():
        m = store.mastery(ln)
        rows.append({"learner": ln, "mastery": m, "misconceptions": store.misconceptions(ln),
                     "solved": store.solved(ln), "attempts": store.attempts(ln),
                     "weakest": min(m, key=m.get) if m else None})
    return {"learners": rows, "skills": SKILLS}


@app.get("/api/events")
def events(_: tuple[str, str] = Depends(require("events"))):
    return {**store.offsets(), "schema": store.version}


@app.post("/api/rebuild")
def rebuild(_: tuple[str, str] = Depends(require("rebuild"))):
    before = {ln: store.mastery(ln) for ln in store.learners()}
    out = store.rebuild()
    after = {ln: store.mastery(ln) for ln in store.learners()}
    return {**out, "identical": before == after}
