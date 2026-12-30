from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data
from .core import Desk, Refused

app = FastAPI(title="SOC 2 Type II period evidence desk")
desk = Desk()


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return {"today": data.TODAY.isoformat(), "period": [d.isoformat() for d in data.PERIOD], "owners": data.OWNERS,
            "controls": [desk.view(c) for c in desk.controls], "vulns": desk.ranked_vulns(), "brief": desk.brief(), "log": desk.log,
            "vendors": [{**v, "renews": v["renews"].isoformat()} for v in data.VENDORS]}


@app.get("/api/answer/{cid}")
def answer(cid: str):
    return {"answer": desk.answer(cid)}


class Plan(BaseModel):
    owner: str = ""
    due: date | None = None


class Text(BaseModel):
    text: str = Field("", max_length=300)


@app.post("/api/controls/{cid}/plan")
def plan(cid: str, p: Plan):
    if p.due is None:
        raise Refused("Choose a fix date")
    desk.plan(cid, p.owner, p.due)
    return {"ok": True}


@app.post("/api/controls/{cid}/collect")
def collect(cid: str):
    desk.collect(cid)
    return {"ok": True}


@app.post("/api/controls/{cid}/respond")
def respond(cid: str, t: Text):
    desk.respond(cid, t.text)
    return {"ok": True}


@app.post("/api/vulns/{vid}/assign")
def assign(vid: str, p: Plan):
    desk.assign_vuln(vid, p.owner)
    return {"ok": True}


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}
