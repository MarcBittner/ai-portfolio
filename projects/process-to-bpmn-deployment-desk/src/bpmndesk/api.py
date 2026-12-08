"""FastAPI app: generate BPMN, explain it, run it against a simulated legacy system, diagnose, patch with approval."""
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from bpmndesk import __version__, bpmn, diagnose, engine, evaluate, gateway, legacy, narrate
from bpmndesk.cases import CASES, SAMPLES
from bpmndesk.parse import parse

STATIC = Path(__file__).parent / "static"
SESSIONS: dict[str, dict] = {}
app = FastAPI(title="process-to-bpmn-deployment-desk", version=__version__)


class GenIn(BaseModel):
    text: str = Field(max_length=1500)


class ExplainIn(GenIn):
    audience: str = Field(pattern="^(engineer|business)$")
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class RunIn(GenIn):
    case: str = Field(pattern="^(small|large)$")
    fault: str = Field(pattern="^(none|date_format|soft_error|slow|auth_expired)$")
    sid: str = Field(min_length=4, max_length=40, pattern="^[A-Za-z0-9_-]+$")
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class DecideIn(BaseModel):
    sid: str = Field(min_length=4, max_length=40, pattern="^[A-Za-z0-9_-]+$")
    action: str = Field(pattern="^(approve|reject)$")


def _visitor(req: Request) -> str:
    return ((req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0]).strip()


def _session(sid: str) -> dict:
    if sid not in SESSIONS:
        if len(SESSIONS) >= 300:
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[sid] = {"cfg": engine.default_config(), "pending": None, "audit": [], "playbook": []}
    return SESSIONS[sid]


def _graph(text: str):
    m = parse(text)
    if m.errors:
        return m, None, m.errors
    g = bpmn.build_graph(m)
    return m, g, bpmn.validate(g)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/config")
def config() -> dict:
    return {"samples": SAMPLES, "cases": CASES, "faults": list(legacy.FAULTS), "llm_gateway": gateway.configured(),
            "default_config": engine.default_config()}


@app.post("/api/generate")
def generate(body: GenIn) -> dict:
    m, g, errs = _graph(body.text)
    if not g or errs:
        return {"ok": False, "errors": errs}
    return {"ok": True, "errors": [], "xml": bpmn.to_xml(g, m.title), "svg": bpmn.to_svg(g), "facts": bpmn.facts(g)}


@app.post("/api/explain")
def explain(body: ExplainIn, req: Request) -> dict:
    _, g, errs = _graph(body.text)
    if not g or errs:
        raise HTTPException(422, "; ".join(errs))
    f = bpmn.facts(g)
    return narrate.narrate(body.audience, f, narrate.explain_template(body.audience, f), body.engine, _visitor(req))


@app.post("/api/run")
def run(body: RunIn, req: Request) -> dict:
    _, g, errs = _graph(body.text)
    if not g or errs:
        raise HTTPException(422, "; ".join(errs))
    s = _session(body.sid)
    r = engine.run(g, CASES[body.case], s["cfg"], body.fault)
    out = {"status": r["status"], "trail": r["trail"], "log": r["log"], "config": s["cfg"], "failed_element": r["failed_element"]}
    if r["status"] == "incident":
        kind = diagnose.classify("\n".join(r["log"]))
        prop = diagnose.propose(kind, s["cfg"])
        s["pending"] = prop and {**prop, "element": r["failed_element"]}
        el = g.nodes[r["failed_element"]]["name"]
        why = prop["why"] if prop else "No rule matched; escalate to an engineer."
        facts = {"element": el, "class": kind, "fix": prop["patch"] if prop else {}, "before": prop["before"] if prop else {}}
        out["diagnosis"] = {"class": kind, "proposal": prop,
                            "narration": narrate.narrate("incident", facts, narrate.incident_template(kind, why, el), body.engine, _visitor(req))}
    else:
        s["pending"] = None
    return out


@app.post("/api/patch/decide")
def decide(body: DecideIn) -> dict:
    s = _session(body.sid)
    p = s["pending"]
    if not p:
        raise HTTPException(409, "no pending proposal")
    if body.action == "approve":
        s["cfg"].update(p["patch"])
        s["playbook"].append({"pattern": p["kind"], "rule": p["runbook"], "applied": p["patch"]})
    s["audit"].append({"at": time.strftime("%H:%M:%S", time.gmtime()), "action": body.action, "class": p["kind"],
                       "element": p["element"], "patch": p["patch"]})
    s["pending"] = None
    return {"config": s["cfg"], "audit": s["audit"], "playbook": s["playbook"]}


@app.get("/api/session/{sid}")
def session(sid: str) -> dict:
    s = _session(sid)
    return {"config": s["cfg"], "audit": s["audit"], "playbook": s["playbook"]}


@app.post("/api/session/{sid}/reset")
def reset(sid: str) -> dict:
    SESSIONS.pop(sid, None)
    return session(sid)


@app.get("/api/eval")
def evaluation() -> dict:
    return {"generation": evaluate.generation(), "incidents": evaluate.incidents()}


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    return FileResponse(STATIC / "index.html")
