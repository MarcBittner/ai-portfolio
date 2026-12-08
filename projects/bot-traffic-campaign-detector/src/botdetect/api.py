import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from botdetect import __version__, detect, enforce, evaluate, model, narrate, service, store

HERE = Path(__file__).parent
app = FastAPI(title="bot-traffic-campaign-detector", version=__version__)
_eval: dict = {}


class CaseIn(BaseModel):
    campaign: int = 1
    case: str


class LabelIn(CaseIn):
    verdict: str


class Decision(BaseModel):
    approve: bool


def _campaign(n: int) -> int:
    if n not in (1, 2):
        raise HTTPException(422, "campaign must be 1 or 2")
    return n


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/run")
def run(campaign: int = 1) -> dict:
    return service.summary(_campaign(campaign))


@app.get("/api/case")
def case(campaign: int, id: str) -> dict:
    cs = service.case(_campaign(campaign), id)
    if cs is None:
        raise HTTPException(404, "no such case")
    c = service.campaign(campaign)
    res = c.run()
    members = set(cs["members"])
    sample = cs["members"][:60]
    keep = set(sample)
    edges = [{"a": a, "b": b, "kind": k} for a, b, k in res.edges if a in keep and b in keep][:260]
    rows = c.traffic.rows
    table = [
        {"id": m, "requests": rows[m]["n_req"], "downloads": rows[m]["n_dl"], "likes": rows[m]["n_like"], "subnets": rows[m]["n_ip"], "age_days": round(max(0.0, -rows[m]["signup_t"]) / 86400, 1),
         "anomaly": round(res.scores[m], 1), "model_p": round(res.probs[m], 2), "evidence": sorted(c.incident.get(m, ()))}
        for m in cs["members"][:12]
    ]
    return {**{k: v for k, v in cs.items() if k != "members"}, "members": len(members), "table": table, "graph": {"nodes": sample, "edges": edges}, "example_ids": cs["members"][:4]}


@app.post("/api/note")
def note(body: CaseIn, request: Request) -> dict:
    out = narrate.note(_campaign(body.campaign), body.case, _visitor(request))
    if out is None:
        raise HTTPException(404, "no such case")
    return out


@app.post("/api/propose")
def propose(body: CaseIn) -> dict:
    p, err = enforce.propose(_campaign(body.campaign), body.case)
    if p is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return enforce.public(p)


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    p, err = enforce.decide(pid, body.approve)
    if p is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return enforce.public(p)


@app.post("/api/label")
def label(body: LabelIn) -> dict:
    if body.verdict not in ("confirmed", "rejected", "open"):
        raise HTTPException(422, "verdict must be confirmed, rejected or open")
    if service.case(_campaign(body.campaign), body.case) is None:
        raise HTTPException(404, "no such case")
    service.LABELS[(body.campaign, body.case)] = body.verdict
    service.log("label " + body.verdict, case=body.case, campaign=body.campaign)
    return service.summary(body.campaign)


@app.get("/api/monitor")
def monitor() -> dict:
    labels = list(service.LABELS.values())
    conf, rej = labels.count("confirmed"), labels.count("rejected")
    return {
        "reviewed": conf + rej, "confirmed": conf, "rejected": rej, "analyst_false_positive_rate": round(rej / (conf + rej), 3) if conf + rej else None,
        "proposals": [enforce.public(p) for p in service.PROPOSALS.values()], "audit": service.AUDIT[:40],
    }


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval:
        _eval["r"] = evaluate.full()
    return _eval["r"]


@app.get("/api/sql")
def sql() -> dict:
    return {"account_features": store.SQL_ACCOUNT.strip(), "gaps": store.SQL_GAPS.strip(), "enumeration": store.SQL_SEQ.strip()}


@app.get("/api/ops")
def ops() -> dict:
    return {"version": __version__, "uptime_s": int(time.time() - service.STARTED), "gateway_configured": bool(model.gateway_url()),
            "anomaly_threshold": detect.ANOMALY_THRESHOLD}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
