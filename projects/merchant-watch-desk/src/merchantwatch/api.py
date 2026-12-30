import os
import re
from datetime import timedelta
from functools import lru_cache
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from merchantwatch import data, engine, store, upload

app = FastAPI(title="Merchant Watch Desk")


class Rule(BaseModel):
    key: Literal["late_rate", "refund_rate", "dispute_rate", "volume_jump"]
    window: int = Field(ge=3, le=28)
    threshold: float = Field(gt=0, le=10)
    min_orders: int = Field(ge=0, le=100_000)


class Decision(BaseModel):
    status: Literal["open", "watching", "real", "false_alarm"]
    note: str = Field(default="", max_length=240)


class Upload(BaseModel):
    csv: str


def visitor(x_visitor: str = Header()):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", x_visitor):
        raise HTTPException(400, "X-Visitor must be 8 to 64 letters, digits or dashes")
    return x_visitor


@lru_cache(maxsize=1)
def sample():
    return data.sample()


def portfolio(space):
    if space["csv"]:
        merchants, start = upload.parse(space["csv"])
        return "yours", merchants, start
    return "sample", sample(), data.START


def rules_of(space):
    return [{**d, **space["rules"].get(d["key"], {})} for d in engine.DEFAULTS]


def summary(source, merchants, found):
    if source == "sample":
        return engine.score(merchants, found)
    return {"alerts": len(found)}


def decision_for(decisions, alert):
    """A new limit moves the day an alert fires; the decision stays with it for up to three weeks."""
    if alert["id"] in decisions:
        return decisions[alert["id"]]
    for key, decision in decisions.items():
        monitor, merchant_id, day = key.split(":")
        if (monitor, merchant_id) == (alert["monitor"], alert["merchant"]) and abs(int(day) - alert["day"]) <= 21:
            return decision
    return {}


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state(who: str = Depends(visitor)):
    space = store.load(who)
    source, merchants, start = portfolio(space)
    rules = rules_of(space)
    last = len(merchants[0]["series"]) - 1
    found = engine.alerts(merchants, rules)
    for alert in found:
        decision = decision_for(space["decisions"], alert)
        alert.update(status=decision.get("status", "open"), note=decision.get("note", ""),
                     date=(start + timedelta(days=alert["day"])).isoformat(), age=last - alert["day"],
                     label=engine.LABELS[alert["monitor"]])
    health = []
    for rule in rules:
        mine = [a for a in found if a["monitor"] == rule["key"]]
        reviewed = [a for a in mine if a["status"] in ("real", "false_alarm")]
        health.append({"key": rule["key"], "alerts": len(mine), "reviewed": len(reviewed),
                       "false_alarms": sum(a["status"] == "false_alarm" for a in reviewed)})
    return {"source": source, "merchants": len(merchants), "days": last + 1,
            "monitors": [{**r, "label": engine.LABELS[r["key"]], "changed": r["key"] in space["rules"]} for r in rules],
            "alerts": found, "health": health, "score": summary(source, merchants, found)}


@app.get("/api/merchants/{merchant_id}")
def merchant(merchant_id: str, monitor: str, who: str = Depends(visitor)):
    space = store.load(who)
    source, merchants, start = portfolio(space)
    found = next((m for m in merchants if m["id"] == merchant_id), None)
    rule = next((r for r in rules_of(space) if r["key"] == monitor), None)
    if not found or not rule:
        raise HTTPException(404, "merchant or monitor: not found")
    values = [engine.reading(found["series"], rule, d) for d in range(len(found["series"]))]
    return {"name": found["name"], "sector": found["sector"], "first_date": start.isoformat(),
            "threshold": rule["threshold"], "values": [round(v[0], 4) if v else None for v in values],
            "note": data.NOTES.get(merchant_id, "Nothing was planted on this merchant.") if source == "sample" else ""}


@app.post("/api/replay")
def replay(rule: Rule, who: str = Depends(visitor)):
    space = store.load(who)
    source, merchants, _ = portfolio(space)
    live = rules_of(space)
    draft = [rule.model_dump() if r["key"] == rule.key else r for r in live]
    before, after = engine.alerts(merchants, live), engine.alerts(merchants, draft)
    old, new = {a["merchant"] for a in before}, {a["merchant"] for a in after}
    names = {m["id"]: m["name"] for m in merchants}
    return {"live": summary(source, merchants, before), "draft": summary(source, merchants, after),
            "newly_alerted": sorted(names[m] for m in new - old), "no_longer": sorted(names[m] for m in old - new)}


@app.post("/api/monitors")
def publish(rule: Rule, who: str = Depends(visitor)):
    space = store.load(who)
    store.save(who, rules={**space["rules"], rule.key: rule.model_dump()})
    return {"ok": True}


@app.post("/api/alerts/{alert_id}")
def decide(alert_id: str, decision: Decision, who: str = Depends(visitor)):
    space = store.load(who)
    _, merchants, _ = portfolio(space)
    if alert_id not in {a["id"] for a in engine.alerts(merchants, rules_of(space))}:
        raise HTTPException(404, "alert: not found under the published monitors")
    store.save(who, decisions={**space["decisions"], alert_id: decision.model_dump()})
    return {"ok": True}


@app.post("/api/data")
def use_data(body: Upload, who: str = Depends(visitor)):
    try:
        upload.parse(body.csv)
    except (ValueError, TypeError) as error:
        raise HTTPException(422, str(error)) from None
    store.save(who, csv=body.csv, decisions={})
    return {"ok": True}


@app.post("/api/reset")
def reset(who: str = Depends(visitor)):
    store.clear(who)
    return JSONResponse({"ok": True})


dist = os.environ.get("WEB_DIST", "")
if os.path.isdir(dist):
    app.mount("/", StaticFiles(directory=dist, html=True))
