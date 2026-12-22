from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .desk import Desk, Refused

app = FastAPI(title="partner-site-model-desk")
desk = Desk()
PAGE = Path(__file__).parent / "static" / "index.html"


class Review(BaseModel):
    candidate: str
    accepted: bool


class Train(BaseModel):
    only: str | None = None


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/overview")
def overview():
    return desk.overview()


@app.post("/api/jobs/run-next")
def run_next(x_role: str = Header("scientist")):
    return {"job": desk.run_next(x_role)}


@app.get("/api/jobs/{job_id}/results")
def results(job_id: str, x_role: str = Header("scientist")):
    return desk.results(x_role, job_id)


@app.post("/api/jobs/{job_id}/review")
def review(job_id: str, body: Review, x_role: str = Header("scientist")):
    desk.review(x_role, job_id, body.candidate, body.accepted)
    return {"ok": True}


@app.post("/api/jobs/{job_id}/review-rest")
def review_rest(job_id: str, x_role: str = Header("scientist")):
    desk.review_rest(x_role, job_id)
    return {"ok": True}


@app.post("/api/model/train")
def train(body: Train, x_role: str = Header("scientist")):
    desk.train(x_role, body.only)
    return desk.candidate


@app.post("/api/model/promote")
def promote(x_role: str = Header("scientist")):
    desk.promote(x_role)
    return {"live": desk.live()["name"]}


@app.get("/api/audit/verify")
def verify():
    return desk.verify()


@app.post("/api/audit/tamper")
def tamper():
    desk.tamper()
    return {"ok": True}


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}
