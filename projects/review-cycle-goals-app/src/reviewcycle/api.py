from contextlib import asynccontextmanager
from hashlib import sha1
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from reviewcycle import service as svc
from reviewcycle.store import backend, db

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_):
    if db().people.count_documents({}) == 0:
        svc.reset()
    yield


app = FastAPI(title="Review cycle and goals", lifespan=lifespan)


@app.middleware("http")
async def no_cache(request: Request, call_next):
    resp = await call_next(request)
    if not request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.exception_handler(svc.Rule)
async def _rule(_, exc: svc.Rule):
    return JSONResponse({"detail": exc.message}, status_code=exc.status)


def viewer(x_user: str | None) -> dict:
    return svc.person(x_user or "")


class GoalIn(BaseModel):
    title: str
    weight: int = Field(ge=1, le=100)


class ProgressIn(BaseModel):
    progress: int = Field(ge=0, le=100)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    text: str


class StatusIn(BaseModel):
    status: str


@app.get("/health")
def health():
    return {"ok": True, "store": backend()}


@app.get("/api/me")
def me(x_user: str | None = Header(None)):
    v = viewer(x_user)
    people = list(db().people.find({}))
    reports = [p for p in people if p["manager"] == v["_id"]]
    return {"user": v, "cycle": svc.cycle(), "store": backend(),
            "reports": reports, "people": [{"_id": p["_id"], "name": p["name"], "role": p["role"]} for p in people]}


@app.get("/api/employees/{eid}")
def employee(eid: str, x_user: str | None = Header(None)):
    v = viewer(x_user)
    goals = svc.goals_for(v, eid)
    return {"goals": goals, "weighted_progress": svc.weighted_progress(goals),
            "review": svc.review_for(v, eid), "name": svc.person(eid)["name"]}


@app.post("/api/goals", status_code=201)
def add_goal(body: GoalIn, x_user: str | None = Header(None)):
    return svc.add_goal(viewer(x_user), body.title, body.weight)


@app.patch("/api/goals/{gid}")
def progress(gid: str, body: ProgressIn, x_user: str | None = Header(None)):
    return svc.set_progress(viewer(x_user), gid, body.progress)


@app.post("/api/employees/{eid}/reviews/{kind}", status_code=201)
def review(eid: str, kind: str, body: ReviewIn, x_user: str | None = Header(None)):
    if kind not in ("self", "manager"):
        raise HTTPException(404, "kind must be self or manager")
    return svc.submit_review(viewer(x_user), eid, kind, body.rating, body.text)


@app.post("/api/cycle/status")
def cycle_status(body: StatusIn, x_user: str | None = Header(None)):
    return svc.set_status(viewer(x_user), body.status)


@app.get("/api/summary")
def summary(x_user: str | None = Header(None)):
    return {"teams": svc.summary(viewer(x_user))}


@app.get("/api/audit")
def audit(x_user: str | None = Header(None)):
    viewer(x_user)
    return {"entries": list(db().audit.find({}, {"_id": 0}).sort("at", -1).limit(30))}


@app.post("/api/reset")
def reset():
    svc.reset()
    return {"ok": True}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    version = sha1((STATIC / "app.js").read_bytes()).hexdigest()[:10]
    return HTMLResponse((STATIC / "index.html").read_text().replace("__V__", version))
