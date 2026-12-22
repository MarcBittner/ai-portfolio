from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .engine import REVIEWERS, Desk, Refused
from .metrics import GLOSSARY
from .roadmap import plan

app = FastAPI(title="Retail report sign-off desk")
desk = Desk()
STATIC = Path(__file__).parent / "static"


class Text(BaseModel):
    text: str = Field(max_length=1200)


class SignOff(BaseModel):
    reviewer: str


class Plan(BaseModel):
    capacity_weeks: int = Field(13, ge=1, le=60)
    hour_rate: float = Field(65, ge=0, le=500)
    week_cost: float = Field(4000, ge=0, le=50000)
    goal: str = Field("balanced", pattern="^(balanced|retain|win|hours)$")


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(KeyError)
def missing(_: Request, exc: KeyError):
    return JSONResponse({"detail": "No report with that name."}, status_code=404)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/reports")
def reports():
    return {"reports": desk.summary(), "reviewers": REVIEWERS, "log": list(reversed(desk.log))}


@app.get("/api/reports/{brand}")
def report(brand: str):
    figures = desk.figures(brand)
    r = desk.reports[brand]
    return {"figures": figures, "status": r["status"], "signed_by": r["signed_by"], "commentary": r["commentary"],
            "numbers": desk.check_text(brand, r["commentary"])}


@app.post("/api/reports/{brand}/check")
def check(brand: str):
    return desk.run_checks(brand)


@app.post("/api/reports/{brand}/certified")
def certified(brand: str):
    desk.use_certified(brand)
    return {"ok": True}


@app.post("/api/reports/{brand}/reload")
def reload(brand: str):
    return {"added": desk.reload_feed(brand)}


@app.post("/api/reports/{brand}/draft")
def draft(brand: str, request: Request):
    text, source = desk.template_summary(brand), "written template"
    if llm.configured():
        try:
            answer = llm.chat(
                "You write a two sentence weekly summary for a retail client. Copy figures exactly; add none.",
                text, visitor=request.client.host if request.client else "", max_tokens=120, timeout=20)
            text, source = answer["text"].strip()[:1200], f"model ({answer['tier']})"
        except llm.GatewayUnavailable:
            pass
    return {"text": text, "source": source, "numbers": desk.save_commentary(brand, text)}


@app.post("/api/reports/{brand}/commentary")
def commentary(brand: str, body: Text):
    return {"numbers": desk.save_commentary(brand, body.text)}


@app.post("/api/reports/{brand}/signoff")
def signoff(brand: str, body: SignOff):
    desk.sign_off(brand, body.reviewer)
    return {"ok": True}


@app.post("/api/reports/{brand}/publish")
def publish(brand: str):
    desk.publish(brand)
    return {"ok": True}


@app.get("/api/client")
def client_view():
    return desk.client_view()


@app.get("/api/glossary")
def glossary():
    return list(GLOSSARY.values())


@app.post("/api/roadmap")
def roadmap(body: Plan):
    return plan(body.capacity_weeks, body.hour_rate, body.week_cost, body.goal)


@app.post("/api/reset")
def reset():
    desk.reset()
    return {"ok": True}
