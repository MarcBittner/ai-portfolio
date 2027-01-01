"""The web app. It keeps nothing between requests: a visitor's choices travel with each one."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import actor, data, drafts, replay, report, rules

STATIC = Path(__file__).parent / "static"
Factor = Literal["unanswered", "low", "not_low"]
Step = Literal["end_sessions", "remove_role", "block_public", "require_mfa", "rotate_keys"]
Agency = Literal["larkspur", "tamarack", "osprey"]


class Choices(BaseModel):
    model_config = ConfigDict(extra="forbid")
    encrypted: Literal["none", "all", "larkspur", "tamarack", "osprey"] = "none"
    reader: Literal["outsider", "nurse"] = "outsider"
    download: Literal["as_logged", "broke_off"] = "as_logged"
    noticed: Literal["next_morning", "nine_days"] = "next_morning"
    nature: Factor = "unanswered"
    recipient: Factor = "unanswered"
    viewed: Factor = "unanswered"
    mitigated: Factor = "unanswered"
    conclude_low: bool = False

    def facts(self):
        try:
            return rules.Facts(**self.model_dump())
        except ValueError as error:
            raise HTTPException(422, str(error)) from None


class Replay(BaseModel):
    steps: list[Step] = Field(min_length=1, max_length=5)


class Draft(BaseModel):
    kind: Literal["summary", "letter"]
    agency: Agency | None = None
    choices: Choices = Choices()


@asynccontextmanager
async def lifespan(_app):
    actor.investigate()
    yield


app = FastAPI(title="Breach notice desk", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/case")
def case():
    inv = actor.investigate()
    return {
        "account": inv["account"],
        "alarm_time": inv["alarm"]["TimeGenerated"],
        "alarm_rule": f"more than {actor.ALARM_READS} files within {actor.ALARM_MINUTES} minutes",
        "log_lines": sum(len(data.build()[t]) for t in ("SigninLogs", "AADNonInteractiveUserSignInLogs",
                                                         "StorageBlobLogs", "AzureActivity")),
        "factors": rules.FACTORS,
        "steps": [{"key": k, "name": n, "note": note, "link": link} for k, (n, note, link) in replay.STEPS.items()],
        "agencies": [{"key": k, "name": a["name"]} for k, a in data.AGENCIES.items()],
    }


@app.post("/api/assess")
def assess(choices: Choices):
    return {**report.assess(choices.facts()), "timeline": report.timeline()}


@app.get("/api/evidence/{key}")
def evidence(key: str):
    if key == "alarm":
        alarm = actor.investigate()["alarm"]
        return {"sql": actor.ALARM_SQL, "kql": actor.ALARM_KQL, "total": 1, "columns": list(alarm),
                "rows": [list(alarm.values())]}
    if key not in actor.investigate()["findings"]:
        raise HTTPException(404, "There is no such finding.")
    return report.evidence(key)


@app.post("/api/replay")
def contain(request: Replay):
    return replay.replay(set(request.steps))


@app.post("/api/draft")
def draft(request: Draft):
    if request.kind == "letter" and not request.agency:
        raise HTTPException(422, "Choose the agency the letter is for.")
    assessment = report.assess(request.choices.facts())
    return drafts.draft(request.kind, assessment, request.agency if request.kind == "letter" else None)


app.mount("/static", StaticFiles(directory=STATIC), name="static")
