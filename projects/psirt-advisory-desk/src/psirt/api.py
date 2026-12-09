from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from psirt import __version__, engine, gateway
from psirt.data import REPORTS

STATIC = Path(__file__).parent / "static"
BY_ID = {r["id"]: r for r in REPORTS}
TRIAGED = {t["id"]: t for t in engine.inbox(REPORTS)}
app = FastAPI(title="psirt-advisory-desk", version=__version__)


class NewReport(BaseModel):
    title: str = Field(min_length=5, max_length=160)
    text: str = Field(min_length=10, max_length=1500)


class Advisory(BaseModel):
    fixed_version: str = Field(default="", max_length=20)
    regression_test: bool = False
    second_reviewer: bool = False
    use_model: bool = False


def _get(rid: str) -> tuple[dict, dict]:
    if rid not in BY_ID:
        raise HTTPException(404, "unknown report")
    return BY_ID[rid], TRIAGED[rid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "reports": len(REPORTS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/inbox")
def inbox() -> list[dict]:
    return [TRIAGED[r["id"]] | {"day": r["day"], "researcher": r["researcher"]} for r in REPORTS]


@app.get("/api/report/{rid}")
def report(rid: str) -> dict:
    r, t = _get(rid)
    return {"report": {k: r[k] for k in ("id", "title", "text", "researcher", "day")}, "triage": t}


@app.post("/api/triage")
def triage_new(body: NewReport) -> dict:
    return engine.triage(body.model_dump() | {"id": "NEW", "day": 10}, list(TRIAGED.values()))


@app.post("/api/advisory/{rid}")
def advisory(rid: str, body: Advisory, request: Request) -> dict:
    r, t = _get(rid)
    gate = engine.publish_gate(t, body.fixed_version, body.regression_test, body.second_reviewer)
    if t["status"] != "triaged":
        return {"advisory": None, "gate": gate, "drafted_by": None}
    impact, drafted_by, note, rejected = "", "template", None, None
    if body.use_model:
        c = engine.CLASSES[t["class"]]
        system = ("You write the Impact section of a public security advisory: two plain sentences for customers. "
                  "No numbers, no exploit details, no claims about whether it was exploited or fixed.")
        prompt = f"Weakness: {c['name']}. Component: {engine.COMPONENTS[t['component']]['name'].split(' (')[0]}. Effect: {c['impact']}"
        fwd = request.headers.get("x-forwarded-for", "")
        try:
            g = gateway.chat(system, prompt, fwd.split(",")[0].strip()[:64], 90)
        except RuntimeError as e:
            note = f"Model not used: {e}. Template text shown."
        else:
            if g["tier"] == "offline":
                note = "The gateway answered from its offline tier (no language model). Template text shown."
            elif reason := engine.check_impact(g["text"]):
                note, rejected = f"Model draft rejected: {reason}. Template text shown.", g["text"].strip()
            else:
                impact, drafted_by = g["text"].strip().removeprefix("Impact:").strip(), f"model ({g['tier']} tier, {g['model']})"
    return {"advisory": engine.advisory(t, r["researcher"], body.fixed_version.strip(), impact), "gate": gate,
            "drafted_by": drafted_by, "note": note, "rejected_draft": rejected}


@app.get("/api/eval")
def evaluation() -> dict:
    return engine.evaluate(REPORTS)
