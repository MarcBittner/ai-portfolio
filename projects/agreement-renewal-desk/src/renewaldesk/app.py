import copy
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import data, rules

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Agreement renewal desk")


def fresh() -> dict:
    accounts = {
        key: {"id": key, "name": name, "industry": industry, "executive": executive,
              "suites": [dict(zip(("name", "bought", "used", "value", "ends"), s)) for s in suites]}
        for key, name, industry, executive, suites in data.ACCOUNTS
    }
    return {"accounts": accounts, "pipeline": copy.copy(data.OPENING_PIPELINE)}


STATE = fresh()


def account(key: str) -> dict:
    if key not in STATE["accounts"]:
        raise HTTPException(404, "No such account")
    return STATE["accounts"][key]


def summary(a: dict) -> dict:
    s = a["suites"]
    return {"id": a["id"], "name": a["name"], "industry": a["industry"], "annual": rules.annual_value(s),
            "adoption": rules.adoption(s), "days": rules.days_to_renewal(s), "play": rules.play(s),
            "stage": STATE["pipeline"].get(a["id"])}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/territory")
def territory() -> dict:
    rows = sorted((summary(a) for a in STATE["accounts"].values()),
                  key=lambda r: (r["play"]["rank"], r["days"]))
    amounts = {r["id"]: r["annual"] for r in rows}
    due = [r for r in rows if r["days"] <= rules.RENEWAL_WINDOW_DAYS]
    return {
        "as_of": data.AS_OF,
        "accounts": rows,
        "forecast": rules.forecast(STATE["pipeline"], amounts, data.QUARTER_TARGET),
        "due": sum(r["annual"] for r in due),
        "at_risk": sum(r["annual"] for r in due if r["adoption"] < rules.LOW_ADOPTION),
        "stages": list(rules.STAGES),
    }


@app.get("/api/accounts/{key}")
def detail(key: str, term: Literal["3", "5"] = "3", growth: int = Query(10, ge=0, le=50)) -> dict:
    a = account(key)
    return summary(a) | {
        "executive": a["executive"], "suites": a["suites"],
        "agreement": rules.agreement(a["suites"], int(term), growth),
        "brief": rules.brief(a["name"], a["executive"], a["suites"]),
    }


class Stage(BaseModel):
    stage: Literal["Qualify", "Design", "Propose", "Commit", "Remove"]


@app.put("/api/pipeline/{key}")
def set_stage(key: str, body: Stage) -> dict:
    account(key)
    if body.stage == "Remove":
        STATE["pipeline"].pop(key, None)
    else:
        STATE["pipeline"][key] = body.stage
    return territory()


@app.post("/api/accounts/{key}/rollout")
def rollout(key: str) -> dict:
    """One rollout wave: the least used suite gains up to 15 points of its licences."""
    a = account(key)
    worst = min(a["suites"], key=lambda s: s["used"] / s["bought"])
    worst["used"] = min(worst["bought"], worst["used"] + round(worst["bought"] * rules.ROLLOUT_STEP))
    return {"suite": worst["name"], "used": worst["used"]}


@app.post("/api/reset")
def reset() -> dict:
    STATE.update(fresh())
    return territory()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
