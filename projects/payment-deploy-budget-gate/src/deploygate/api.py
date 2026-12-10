from __future__ import annotations

import uuid
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import deploys, evaluate, gate, llm, record, sim, slo
from .investigate import investigate

app = FastAPI(title="Payment deploy budget gate")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 200


@lru_cache(maxsize=16)
def scenario(key: str) -> sim.Scenario:
    return sim.build(key)


class Open(BaseModel):
    scenario: str


class Ref(BaseModel):
    incident: str


class Decide(Ref):
    action: str
    approver: str = Field(min_length=2, max_length=40)


def get(incident: str) -> dict:
    if incident not in SESSIONS:
        raise HTTPException(404, "incident expired; open the scenario again")
    return SESSIONS[incident]


@app.get("/health")
def health():
    return {"ok": True, "model_configured": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases():
    return [deploys.view(r) for r in deploys.RELEASES.values()]


@app.post("/api/releases/{key}/note")
def release_note(key: str):
    if key not in deploys.RELEASES:
        raise HTTPException(404, "no such release")
    return deploys.team_note(deploys.RELEASES[key], visitor=uuid.uuid4().hex[:12])


@app.get("/api/scenarios")
def scenarios():
    return [{"key": k, "title": v[0], "blurb": v[1]} for k, v in sim.SPECS.items()]


@app.post("/api/open")
def open_incident(body: Open):
    if body.scenario not in sim.SPECS:
        raise HTTPException(404, "no such scenario")
    sc = scenario(body.scenario)
    iid = uuid.uuid4().hex[:12]
    board = [slo.evaluate(sc.series[n], s, sim.NOW) for n, s in slo.SLOS.items()]
    mine = next(b for b in board if b["service"] == sc.service)
    chain = record.Chain()
    chain.add("alert", "slo-engine", f"{sc.service}: {mine['decision']} (1h burn {mine['burn_1h']}x, 5m burn {mine['burn_5m']}x)")
    SESSIONS[iid] = {"sc": sc, "chain": chain, "result": None, "action": None}
    while len(SESSIONS) > MAX_SESSIONS:
        SESSIONS.popitem(last=False)
    series = sc.series[sc.service]
    spark = [round(slo.burn(series, slo.SLOS[sc.service], m, 5), 2) for m in range(sim.NOW - 59, sim.NOW + 1)]
    return {"incident": iid, "title": sc.title, "service": sc.service, "board": board, "spark": spark,
            "evidence": [{"id": e.id, "kind": e.kind, "text": e.text} for e in sc.evidence]}


@app.post("/api/investigate")
def run_investigation(body: Ref):
    s = get(body.incident)
    result = investigate(s["sc"], visitor=body.incident)
    s["result"] = result
    model = result["model"]
    who = f"rules + {model['label']}" if model.get("used") else "rules"
    s["chain"].add("investigation", who, f"cause {result['cause']}, evidence {', '.join(result['evidence'])}")
    return result | {"actions": [{"key": k, "text": v} for k, v in gate.ACTIONS.items()]}


@app.post("/api/decide")
def decide(body: Decide):
    s = get(body.incident)
    if not s["result"]:
        raise HTTPException(409, "investigate first")
    allowed, why = gate.check(s["sc"], body.action, s["result"]["cause"])
    approver = body.approver.strip()
    if not allowed:
        s["chain"].add("blocked", approver, f"{body.action}: {why}")
        return {"allowed": False, "why": why}
    s["chain"].add("approval", approver, f"approved {body.action}: {why}")
    outcome = gate.execute(s["sc"], body.action)
    s["chain"].add("action", "runbook-bot", outcome["effect"])
    s["action"] = body.action
    return {"allowed": True, "why": why, "outcome": outcome}


@app.post("/api/postmortem")
def postmortem(body: Ref):
    s = get(body.incident)
    if not s["result"]:
        raise HTTPException(409, "investigate first")
    pm = record.postmortem(s["sc"], s["result"]["cause"], s["action"] or "no action taken", s["chain"], visitor=body.incident)
    chain = s["chain"]
    return pm | {"audit": chain.entries, "chain_valid": chain.verify(), "controls": record.controls(chain)}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()


@app.get("/api/rules.yaml", response_class=PlainTextResponse)
def rules_yaml():
    return slo.prometheus_rules()
