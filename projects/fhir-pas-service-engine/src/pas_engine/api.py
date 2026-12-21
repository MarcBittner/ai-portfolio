from __future__ import annotations

import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from pas_engine import __version__, llm
from pas_engine.agentcfg import AgentLifecycle, broken_config, default_config
from pas_engine.bus import TOPICS, PasAdaptor, ServiceBus
from pas_engine.engines import SyncLetterEngine, TriageEngine
from pas_engine.obs import Metrics
from pas_engine.pas import X12_278_CROSSWALK, parse_claim_response, sample_request, sample_response

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="fhir-pas-service-engine", version=__version__)

LOCK = threading.Lock()
BUS = ServiceBus()
ADAPTOR = PasAdaptor(BUS)
METRICS = Metrics()
SYNC = SyncLetterEngine(METRICS)
TRIAGE = TriageEngine()
AGENT = AgentLifecycle()
LAST_DECISION: dict | None = None


class IngestBody(BaseModel):
    scenario: str = "approve"
    event: dict | None = None


class ResponseBody(BaseModel):
    scenario: str = "approved"
    bundle: dict | None = None


class LetterBody(BaseModel):
    scenario: str = "approved"
    decision: dict | None = None
    simulate_timeout: bool = False


class TriageBody(BaseModel):
    scenario: str = "approved"
    decision: dict | None = None


class RequestBody(BaseModel):
    scenario: str = "approved"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "") or "pas-engine"


def _decision_for(scenario: str, decision: dict | None) -> dict:
    if decision:
        return decision
    parsed = parse_claim_response(sample_response(scenario))
    if not parsed["ok"] or not parsed["decision"]:
        raise HTTPException(422, "could not parse the sample payer response")
    return parsed["decision"]


def _metrics_summary() -> dict:
    active = AGENT.active()
    slo = ((active or {}).get("config") or {}).get("slo") or {}
    return METRICS.summary(
        deadline_ms=int(slo.get("deadline_ms", 12000)),
        max_fallback_rate=float(slo.get("max_fallback_rate", 0.25)),
        max_guardrail_rejects=int(slo.get("max_guardrail_rejects", 0)),
    )


def _agent_view() -> dict:
    view = AGENT.state_view()
    view["metrics"] = _metrics_summary()
    return view


@app.get("/health")
def health():
    return {"ok": True, "version": __version__, "gateway": bool(llm.gateway_url())}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {
        "requests": {s: sample_request(s) for s in ("approve", "invalid")},
        "responses": {s: sample_response(s) for s in ("approved", "denied", "pended")},
        "crosswalk": X12_278_CROSSWALK,
        "config": default_config(),
        "broken_config": broken_config(),
        "topics": list(TOPICS.values()),
    }


@app.post("/api/adaptor/ingest")
def adaptor_ingest(body: IngestBody):
    event = body.event if body.event is not None else sample_request(body.scenario)
    with LOCK:
        return ADAPTOR.ingest(event)


@app.post("/api/adaptor/response")
def adaptor_response(body: ResponseBody):
    global LAST_DECISION
    bundle = body.bundle if body.bundle is not None else sample_response(body.scenario)
    with LOCK:
        res = ADAPTOR.handle_response(bundle)
        if res.get("ok") and res.get("decision"):
            LAST_DECISION = res["decision"]
    return res


@app.post("/api/engine/letter")
def engine_letter(body: LetterBody, request: Request):
    decision = _decision_for(body.scenario, body.decision)
    kwargs: dict = {}
    if body.simulate_timeout:
        kwargs = {"deadline_ms": 1200, "simulate_slow_ms": 3000}
    return SYNC.generate(decision, visitor=_visitor(request), **kwargs)


@app.post("/api/engine/triage")
def engine_triage(body: TriageBody):
    decision = _decision_for(body.scenario, body.decision)
    with LOCK:
        return TRIAGE.enqueue(decision)


@app.post("/api/engine/triage/drain")
def engine_triage_drain():
    with LOCK:
        return TRIAGE.drain()


@app.get("/api/agent/state")
def agent_state():
    with LOCK:
        return _agent_view()


@app.post("/api/agent/validate")
def agent_validate():
    with LOCK:
        return AGENT.validate()


@app.post("/api/agent/stage")
def agent_stage():
    with LOCK:
        return AGENT.stage(SYNC)


@app.post("/api/agent/promote")
def agent_promote():
    with LOCK:
        return AGENT.promote(SYNC)


@app.post("/api/agent/rollback")
def agent_rollback():
    with LOCK:
        return AGENT.rollback()


@app.post("/api/agent/request")
def agent_request(body: RequestBody, request: Request):
    decision = _decision_for(body.scenario, None)
    out = AGENT.production_request(SYNC, decision, visitor=_visitor(request))
    if not out.get("ok"):
        raise HTTPException(409, out.get("error", "no production agent deployed"))
    return out


@app.post("/api/agent/broken")
def agent_broken():
    with LOCK:
        return AGENT.load_broken()


@app.post("/api/agent/reset")
def agent_reset():
    with LOCK:
        return AGENT.reset()


@app.get("/api/bus")
def bus_log():
    with LOCK:
        return {"messages": BUS.log[-40:], "stats": BUS.stats}


@app.get("/api/metrics")
def metrics():
    with LOCK:
        return _metrics_summary()


@app.post("/api/reset")
def reset_all():
    global LAST_DECISION
    with LOCK:
        BUS.reset()
        ADAPTOR.reset()
        METRICS.requests.clear()
        TRIAGE.reset()
        AGENT.reset()
        LAST_DECISION = None
    return {"ok": True}
