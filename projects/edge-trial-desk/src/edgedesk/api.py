from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import advice, rules, traffic

app = FastAPI(title="Edge trial desk")
STATIC = Path(__file__).parent / "static"
HOUR = traffic.hour()
Rule = Literal["rate", "script", "datacenter", "tool", "login", "hoard"]
Allow = Literal["crawler", "partner", "agent"]


class Trial(BaseModel):
    edge: Literal["cloudfront", "nginx", "varnish", "none"] = "cloudfront"
    web: bool = True
    app: bool = True
    api: bool = True
    on: set[Rule] = Field(default_factory=set)
    allow: set[Allow] = Field(default_factory=set)
    rate_limit: Literal[30, 100, 500] = 100
    challenge: bool = False
    app_sdk: bool = False
    monitor: bool = True
    audience: Literal["engineer", "executive"] = "engineer"


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options():
    return {"rules": rules.RULES, "allow": rules.ALLOW, "edges": {k: v[0] for k, v in advice.EDGES.items()}}


@app.post("/api/trial")
def trial(t: Trial):
    result = rules.replay(HOUR, on=t.on, allow=t.allow, rate_limit=t.rate_limit, challenge=t.challenge,
                          app_sdk=t.app and t.app_sdk)
    deployment = advice.plan(t.edge, t.web, t.app, t.api)
    return {**result, "plan": deployment, "readout": advice.readout(t.audience, t.monitor, result, deployment)}
