"""FastAPI app: alert storms, correlation into incidents, evidence, gated runbooks, audit, eval."""
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from fleetdesk import __version__, gateway, llm
from fleetdesk.actions import Audit, dry_run
from fleetdesk.analyze import blast, correlate, detail, postmortem, proposals
from fleetdesk.evaluate import load_baseline, run
from fleetdesk.scenarios import BY_ID, FLEET, GUIDED, STORMS, clock

STATIC = Path(__file__).parent / "static"
AUDIT = Audit()
app = FastAPI(title="vector-db-fleet-incident-desk", version=__version__)


class AnalyzeIn(BaseModel):
    storm_id: str
    incident: str
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class StormIn(BaseModel):
    storm_id: str


class ApproveIn(BaseModel):
    storm_id: str
    command: str = Field(max_length=300)
    approver: str = Field(default="on-call", max_length=40)
    second_approver: str = Field(default="", max_length=40)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _storm(storm_id: str):
    st = BY_ID.get(storm_id)
    if not st:
        raise HTTPException(404, "unknown storm")
    return st


def _in_scope(command: str, clusters: list[str]) -> bool:
    m = re.search(r"-n (\S+)", command)
    c = re.search(r"--(?:kube-)?context (\S+)", command)
    return (not m or m.group(1) == "milvus") and (not c or c.group(1) in clusters)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "storms": len(STORMS), "clusters": len(FLEET)}


@app.get("/api/config")
def config() -> dict:
    tot = blast([c.id for c in FLEET])
    return {"llm_gateway": gateway.configured(), "guided": list(GUIDED), "baseline": load_baseline()["overall"],
            "fleet": {"clusters": tot["clusters"], "tenants": tot["tenants"], "nodes": tot["nodes"], "clouds": tot["clouds"]}}


@app.get("/api/storms")
def storms() -> list[dict]:
    return [{"id": s.id, "title": s.title, "alerts": len(s.alerts), "guided": s.id in GUIDED} for s in STORMS]


@app.post("/api/correlate")
def correlate_storm(body: StormIn) -> dict:
    st = _storm(body.storm_id)
    res = correlate(st)
    rows = []
    for i in res["incidents"]:
        d = detail(st, i, res["redactions"])
        rows.append({"key": i["key"], "cause": i["cause"], "cause_label": i["cause_label"], "suppressed": i["suppressed"],
                     "clusters": i["clusters"], "alerts": i["alerts"], "naive_groups": i["naive_groups"],
                     "root": d["root"]["root"], "severity": "none" if i["suppressed"] else d["slo"]["severity"],
                     "tenants": d["blast"]["tenants"], "tenant_pct": d["blast"]["tenant_pct"]})
    live = [r for r in rows if not r["suppressed"]]
    naive = sum(i["naive_groups"] for i in res["incidents"])
    return {"storm_id": st.id, "title": st.title, "alerts": len(st.alerts), "log_lines": len(st.logs),
            "incidents": rows, "reduction": {"alerts": len(st.alerts), "incidents": len(live),
                                             "suppressed": len(rows) - len(live), "per_cluster_pages": naive},
            "redactions": res["redactions"],
            "alert_list": [{"id": a.id, "clock": clock(a.t), "cluster": a.cluster, "component": a.component,
                            "name": a.name, "severity": a.severity,
                            "incident": next(r["key"] for r in rows if a.id in r["alerts"])} for a in st.alerts]}


@app.post("/api/analyze")
def analyze(body: AnalyzeIn, req: Request) -> dict:
    st = _storm(body.storm_id)
    res = correlate(st)
    inc = next((i for i in res["incidents"] if i["key"] == body.incident), None)
    if not inc:
        raise HTTPException(404, "unknown incident")
    d = detail(st, inc, res["redactions"])
    summary = {k: v for k, v in inc.items() if k != "logs"}
    narrative = {"source": "offline", "tier": "offline", "label": "deterministic template, no model called",
                 "text": llm.offline_narrative(summary, d), "valid": True, "reason": "built from computed evidence ids",
                 "commands": []}
    if body.engine == "llm" and not inc["suppressed"]:
        r = llm.narrate(summary, d, _visitor(req))
        if not r["ok"]:
            narrative["note"] = f"model unavailable ({r['error']}); showing the deterministic text"
        elif r["valid"]:
            narrative = {"source": "model", **{k: r[k] for k in ("tier", "label", "text", "valid", "reason", "commands")}}
        else:
            narrative["note"] = (f"model answer rejected: {r['reason']}. Rejected text: {r['text'][:300]!r}. "
                                 f"Showing the deterministic text (model tier: {r['tier']}).")
            narrative["commands"] = r["commands"]
    props = proposals(inc["cause"], inc["clusters"], d["changes"]["culprits"], st, inc["release"])
    for c in narrative["commands"] if narrative["source"] == "model" else []:
        if c["allowed"] and _in_scope(c["command"], inc["clusters"]) and c["command"] not in {p["command"] for p in props}:
            props.append({"command": c["command"], "why": "suggested by the model, passed the allow-list",
                          "source": "model", "second_approver": False})
    return {**d, "storm_id": st.id, "narrative": narrative, "proposals": props, "redactions": res["redactions"],
            "postmortem": postmortem(st, inc, d)}


@app.post("/api/approve")
def approve(body: ApproveIn) -> dict:
    _storm(body.storm_id)
    res = dry_run(body.command, body.second_approver)
    return AUDIT.add({"storm": body.storm_id, "command": body.command, "approver": body.approver,
                      "second_approver": body.second_approver, **res})


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT.rows()


@app.get("/api/eval")
def evaluation() -> dict:
    return {**run(), "baseline": load_baseline()["overall"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
