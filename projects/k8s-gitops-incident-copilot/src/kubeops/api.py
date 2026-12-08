"""FastAPI app: incident picker, evidence + redaction, analysis, gated remediation, audit, eval."""
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from kubeops import __version__, gateway, llm
from kubeops.actions import Audit, dry_run
from kubeops.analyze import LABEL, classify, correlate, postmortem, prepare, proposals, slo, timeline
from kubeops.evaluate import load_baseline, run
from kubeops.scenarios import BY_ID, GUIDED, INCIDENTS, clock

STATIC = Path(__file__).parent / "static"
AUDIT = Audit()
app = FastAPI(title="k8s-gitops-incident-copilot", version=__version__)


class AnalyzeIn(BaseModel):
    incident_id: str
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class ApproveIn(BaseModel):
    incident_id: str
    command: str = Field(max_length=300)
    approver: str = Field(default="on-call", max_length=40)
    second_approver: str = Field(default="", max_length=40)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _in_scope(command: str, namespace: str) -> bool:
    m = re.search(r"-n (\S+)", command)
    return not m or m.group(1) == namespace


def _inc(incident_id: str):
    inc = BY_ID.get(incident_id)
    if not inc:
        raise HTTPException(404, "unknown incident")
    return inc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "incidents": len(INCIDENTS)}


@app.get("/api/config")
def config() -> dict:
    return {"llm_gateway": gateway.configured(), "guided": list(GUIDED), "baseline": load_baseline()["overall"]}


@app.get("/api/incidents")
def incidents() -> list[dict]:
    return [{"id": i.id, "title": i.title, "cloud": i.cloud, "cluster": i.cluster, "service": i.service,
             "guided": i.id in GUIDED} for i in INCIDENTS]


@app.get("/api/incidents/{incident_id}")
def incident(incident_id: str) -> dict:
    inc = _inc(incident_id)
    items, redactions = prepare(inc)
    return {"id": inc.id, "title": inc.title, "cloud": inc.cloud, "cluster": inc.cluster, "namespace": inc.namespace,
            "service": inc.service, "alert_clock": clock(0), "evidence": items, "redactions": redactions,
            "slo": slo(inc)}


@app.post("/api/analyze")
def analyze(body: AnalyzeIn, req: Request) -> dict:
    inc = _inc(body.incident_id)
    items, redactions = prepare(inc)
    cause, hits = classify(items)
    corr = correlate(items, cause, inc.service, inc.cluster)
    burn = slo(inc)
    by = {i["id"]: i for i in items}
    culprit = corr["culprit"]
    props = proposals(cause, inc, by[culprit]["text"] if culprit else "")
    support = sorted({e for ids in ([hits[cause]] if cause in hits else []) for e in ids})
    narrative = {"source": "offline", "tier": "offline", "label": "deterministic template, no model called",
                 "text": llm.offline_narrative(cause, LABEL[cause], culprit, support, burn["severity"]),
                 "valid": True, "reason": "built from computed evidence ids", "commands": []}
    if body.engine == "llm":
        res = llm.narrate(inc, items, LABEL[cause], culprit, _visitor(req))
        if not res["ok"]:
            narrative["note"] = f"model unavailable ({res['error']}); showing the deterministic text"
        elif res["valid"]:
            narrative = {"source": "model", **{k: res[k] for k in ("tier", "label", "text", "valid", "reason", "commands")}}
        else:
            narrative["note"] = (f"model answer rejected: {res['reason']}. Rejected text: {res['text'][:300]!r}. "
                                 f"Showing the deterministic text (model tier: {res['tier']}).")
            narrative["commands"] = res["commands"]
    for c in narrative["commands"] if narrative["source"] == "model" else []:
        if c["allowed"] and _in_scope(c["command"], inc.namespace) and c["command"] not in {p["command"] for p in props}:
            props.append({"command": c["command"], "why": "suggested by the model, passed the allow-list",
                          "source": "model", "second_approver": False})
    return {"incident_id": inc.id, "cause": cause, "cause_label": LABEL[cause], "culprit": culprit,
            "signals": {k: v for k, v in hits.items()}, "supporting": support, "correlation": corr["candidates"],
            "slo": burn, "redactions": redactions, "narrative": narrative, "proposals": props,
            "timeline": timeline(items, culprit, clock(0)), "postmortem": postmortem(inc, cause, culprit, burn, items)}


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    _inc(body.incident_id)
    needs2 = body.command.strip().startswith("terraform apply")
    res = dry_run(body.command, needs2, body.second_approver)
    row = AUDIT.add({"incident": body.incident_id, "command": body.command, "approver": body.approver,
                     "second_approver": body.second_approver, **res})
    return row


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT.rows()


@app.get("/api/eval")
def evaluation() -> dict:
    res = run()
    return {**res, "baseline": load_baseline()["overall"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
