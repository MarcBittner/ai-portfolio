import os
import threading
from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from detlib import assistant, evaluate, intel, jobs, sigma
from detlib.attack import BY_ID
from detlib.library import Library
from detlib.telemetry import EVENTS

app = FastAPI(title="detection-library-assistant")
LIB = Library()
STATIC = Path(__file__).parent / "static"
_lock = threading.Lock()
PROPOSALS: dict[str, dict] = {}
AUDIT: list[dict] = []


class Text(BaseModel):
    text: str = Field(max_length=6000)


class Tid(BaseModel):
    technique: str = Field(max_length=12)


class Decision(BaseModel):
    id: str = Field(max_length=20)
    decision: str = Field(pattern="^(approve|reject)$")


def _view(r: dict, y: str | None = None) -> dict:
    out = {"id": r["id"], "title": r["title"], "description": r.get("description", ""), "tags": sigma.tags(r), "testable": LIB.testable(r),
           "yaml": y if y is not None else yaml.safe_dump(r, sort_keys=False)}
    return out


def _translations(r: dict) -> dict:
    return {"spl": sigma.to_spl(r), "kql": sigma.to_kql(r), "opensearch": sigma.to_opensearch(r)}


def _parse_checked(text: str) -> dict:
    try:
        r = sigma.parse(text)
    except sigma.SigmaError as e:
        raise HTTPException(422, str(e)) from e
    r.setdefault("id", "adhoc")
    r.setdefault("title", "untitled")
    r.setdefault("logsource", {"category": "process_creation", "product": "windows"})
    problems = sigma.validate(r)
    if problems:
        raise HTTPException(422, "; ".join(problems))
    return r


@app.get("/health")
def health():
    return {"ok": True, "rules": len(LIB.rules), "events": len(EVENTS)}


@app.get("/api/state")
def state():
    return {"rules": [_view(r, LIB.yaml[i]) | {"yaml": ""} for i, r in LIB.rules.items()], "coverage": LIB.coverage(),
            "reports": {k: {"title": v["title"], "text": v["text"]} for k, v in intel.REPORTS.items()},
            "telemetry": {"events": len(EVENTS), "hosts": len({e["Computer"] for e in EVENTS})},
            "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/rules/{rid}")
def rule(rid: str):
    r = LIB.rules.get(rid)
    if not r:
        raise HTTPException(404, "no such rule")
    return {**_view(r, LIB.yaml[rid]), "translations": _translations(r), "backtest": LIB.backtest(r)}


@app.get("/api/search")
def search(q: str = "", k: int = 5):
    return {"query": q[:200], "hits": LIB.search(q[:200], min(max(k, 1), 10))}


@app.post("/api/translate")
def translate(body: Text):
    r = _parse_checked(body.text)
    return {"translations": _translations(r), "backtest": LIB.backtest(r), "gate": LIB.gate(LIB.backtest(r))}


@app.post("/api/analyze")
def analyze(body: Text):
    return assistant.analyze(LIB, body.text)


@app.post("/api/brief")
def brief(body: Text):
    a = assistant.analyze(LIB, body.text)
    return {"job": jobs.submit("brief", assistant.brief, a["facts"])}


@app.post("/api/draft")
def draft(body: Tid):
    if body.technique not in BY_ID:
        raise HTTPException(422, "unknown technique id")
    return {"job": jobs.submit("draft", _draft_job, body.technique)}


def _draft_job(tid: str) -> dict:
    d = assistant.draft(tid)
    if "rule" in d:
        d["yaml"] = yaml.safe_dump(d["rule"], sort_keys=False)
        d["translations"] = _translations(d["rule"])
        d["backtest"] = LIB.backtest(d["rule"])
        d["gate"] = LIB.gate(d["backtest"])
        tpl = assistant.template_rule(tid)
        if d["gate"] and d["source"] == "model" and tpl:
            d["alternative"] = {"source": "rule-based template", "rule": tpl, "yaml": yaml.safe_dump(tpl, sort_keys=False), "translations": _translations(tpl),
                                "backtest": LIB.backtest(tpl), "gate": LIB.gate(LIB.backtest(tpl))}
    return d


@app.get("/api/jobs/{jid}")
def job(jid: str):
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404, "no such job")
    return j


@app.post("/api/propose")
def propose(body: Text):
    r = _parse_checked(body.text)
    bt = LIB.backtest(r)
    pid = f"p{len(PROPOSALS) + 1}"
    with _lock:
        if len(PROPOSALS) >= 100:
            raise HTTPException(429, "too many proposals for this demo")
        PROPOSALS[pid] = {"id": pid, "yaml": body.text, "rule_id": r["id"], "title": r["title"], "backtest": bt, "gate": LIB.gate(bt), "status": "pending"}
    return PROPOSALS[pid] | {"yaml": ""}


@app.post("/api/decide")
def decide(body: Decision):
    p = PROPOSALS.get(body.id)
    if not p or p["status"] != "pending":
        raise HTTPException(404, "no pending proposal")
    if body.decision == "approve" and p["gate"]:
        AUDIT.append({"proposal": p["id"], "rule": p["title"], "result": "refused", "why": p["gate"]})
        raise HTTPException(409, "refused by the backtest gate: " + "; ".join(p["gate"]))
    if body.decision == "approve":
        r = sigma.parse(p["yaml"])
        r["id"] = f"lib-{len(LIB.rules) + 1:03d}"
        try:
            LIB.add(yaml.safe_dump(r, sort_keys=False))
        except sigma.SigmaError as e:
            raise HTTPException(409, str(e)) from e
        p["status"] = "approved"
        AUDIT.append({"proposal": p["id"], "rule": p["title"], "result": "added", "as": r["id"]})
    else:
        p["status"] = "rejected"
        AUDIT.append({"proposal": p["id"], "rule": p["title"], "result": "rejected"})
    return {"status": p["status"], "coverage": LIB.coverage()}


@app.get("/api/audit")
def audit():
    return AUDIT[-20:]


@app.get("/api/eval")
def eval_():
    return evaluate.run_all(LIB)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
