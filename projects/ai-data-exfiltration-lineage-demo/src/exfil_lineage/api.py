"""FastAPI service: cases, evaluation, narration, scoring, policy."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, baseline, lineage, narrate, policy, scoring
from .data import CASES, DESTINATIONS, IN_SCOPE_GROUPS, SOURCES, USERS

STATIC = Path(__file__).parent / "static"
BY_ID = {c["id"]: c for c in CASES}
HOP_KINDS = {"copy", "summarize", "rename", "encode", "redact", "publish", "export", "paste"}

app = FastAPI(title="exfil-lineage", version=__version__)


class Custom(BaseModel):
    source: str | None = None
    hops: list[str] = Field(default_factory=list, max_length=8)
    approved_clear: bool = False
    destination: str
    content: str = Field(default="", max_length=4000)
    device_group: str = "pilot-windows"
    user_risk: str = "normal"
    os: str = "windows"


class Eval(BaseModel):
    case_id: str | None = None
    custom: Custom | None = None
    mode: str = "enforce"


def _case_from(req: Eval) -> dict:
    if req.mode not in ("enforce", "monitor"):
        raise HTTPException(422, "mode must be enforce or monitor")
    if req.case_id:
        if req.case_id not in BY_ID:
            raise HTTPException(404, "unknown case")
        return BY_ID[req.case_id]
    c = req.custom
    if c is None:
        raise HTTPException(422, "give case_id or custom")
    if c.source is not None and c.source not in SOURCES:
        raise HTTPException(422, "unknown source")
    if c.destination not in DESTINATIONS:
        raise HTTPException(422, "unknown destination")
    if c.user_risk not in USERS:
        raise HTTPException(422, "unknown user_risk")
    bad = [h for h in c.hops if h not in HOP_KINDS]
    if bad:
        raise HTTPException(422, f"unknown hop kind: {bad[0]}")
    hops = [{"kind": k, "where": "chosen in the form", "approved": c.approved_clear
             and k in ("publish", "redact")} for k in c.hops]
    return {"id": "custom", "title": "Your own event", "user": "visitor", "dept": "demo",
            "os": c.os, "device_group": c.device_group, "source": c.source, "hops": hops,
            "destination": c.destination, "content": c.content, "user_risk": c.user_risk,
            "agent": c.destination.startswith("mcp-"), "note": "", "truth": {}}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(CASES)}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{"id": c["id"], "title": c["title"], "os": c["os"], "agent": c["agent"],
             "in_scope": lineage.in_scope(c["device_group"])} for c in CASES]


@app.get("/api/cases/{cid}")
def case(cid: str) -> dict:
    if cid not in BY_ID:
        raise HTTPException(404, "unknown case")
    c = BY_ID[cid]
    out = {k: v for k, v in c.items() if k != "truth"}
    out["destination_name"] = DESTINATIONS[c["destination"]][0]
    out["source_name"] = SOURCES[c["source"]]["name"] if c["source"] else "unknown"
    return out


@app.get("/api/options")
def options() -> dict:
    return {
        "sources": {k: v["name"] for k, v in SOURCES.items()},
        "destinations": {k: v[0] for k, v in DESTINATIONS.items()},
        "device_groups": sorted(IN_SCOPE_GROUPS) + ["byod-unmanaged", "eu-entity"],
        "hops": sorted(HOP_KINDS),
        "user_risk": list(USERS),
    }


@app.post("/api/evaluate")
def evaluate(req: Eval) -> dict:
    c = _case_from(req)
    res = lineage.evaluate(c, req.mode)
    res["baseline"] = baseline.evaluate(c)
    res["case_id"] = c["id"]
    return res


@app.post("/api/narrate")
def narrate_case(req: Eval, request: Request) -> dict:
    c = _case_from(req)
    res = lineage.evaluate(c, req.mode)
    return narrate.narrate(c, res, _visitor(request))


@app.get("/api/score")
def score() -> dict:
    return scoring.run()


@app.get("/api/policy")
def get_policy() -> dict:
    return {"matrix": policy.matrix(), "escalation": "warn becomes block when the insider-risk signal is elevated"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
