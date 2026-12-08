from __future__ import annotations

import ipaddress
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, llm
from . import diagnose as dg
from . import evaluate as ev
from . import netmodel as nm
from . import planner as pl
from . import reqs as rq
from .library import PATTERNS

STATIC = Path(__file__).parent / "static"
MAX_BODY = 60_000

app = FastAPI(title="network-rollout-planner", docs_url=None, redoc_url=None)


class Base(BaseModel):
    customer: str
    requirements: str | None = Field(default=None, max_length=8_000)
    policy: str | None = Field(default=None, max_length=40_000)


class ProbeIn(Base):
    use: str = Field(default="generated", pattern="^(generated|current)$")
    src: str = Field(max_length=60)
    dst: str = Field(max_length=60)
    port: int = Field(ge=1, le=65535)


class ExplainIn(Base):
    kind: str = Field(pattern="^(impact|cause)$")
    key: str = Field(max_length=80)


@app.exception_handler(rq.ReqError)
async def _req_error(_: Request, exc: rq.ReqError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _load(b: Base) -> tuple[dict, list[dict]]:
    if b.customer not in data.CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    c = data.get(b.customer)
    return c, rq.parse(b.requirements if b.requirements is not None else c["requirements"])


def _current(b: Base, c: dict) -> dict:
    if b.policy and b.policy.strip():
        try:
            p = json.loads(b.policy)
        except ValueError as exc:
            raise HTTPException(422, f"policy is not valid JSON: {exc}") from exc
        if not isinstance(p, dict) or not isinstance(p.get("acls", []), list):
            raise HTTPException(422, "policy must be an object with an `acls` list")
        for rule in p.get("acls", []):
            if not isinstance(rule, dict) or not isinstance(rule.get("src", []), list) or not isinstance(rule.get("dst", []), list):
                raise HTTPException(422, "each acl needs `src` and `dst` lists")
        return p
    if c["current_policy"] is None:
        raise HTTPException(422, "this customer has no existing setup: paste a policy to check")
    return c["current_policy"]


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/customers")
def customers():
    return {"customers": [{"id": c["id"], "name": c["name"], "blurb": c["blurb"], "guided": c["guided"],
                           "has_current": c["current_policy"] is not None} for c in data.CUSTOMERS.values()]}


@app.get("/api/customer/{cid}")
def customer(cid: str):
    if cid not in data.CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    c = data.get(cid)
    return {"id": cid, "name": c["name"], "blurb": c["blurb"], "notes": c["notes"], "requirements": c["requirements"],
            "current_policy": data.policy_text(c["current_policy"]), "networks": c["env"]["networks"], "hosts": c["env"]["hosts"],
            "routers": c["env"]["routers"], "nodes": [{k: n[k] for k in ("name", "user", "tags", "kind")} for n in c["env"]["nodes"]]}


@app.post("/api/plan")
def plan(body: Base):
    c, reqs = _load(body)
    policy, env2, router_plan = pl.generate(c["env"], reqs)
    val = pl.validate(policy, env2, reqs)
    risk = pl.risks(c["env"], reqs, policy)
    for r in risk:
        r["sources_ok"] = all(pl.source_exists(s, c["env"], reqs, policy) for s in r["sources"])
    pats = pl.patterns(c["env"], reqs, router_plan)
    return {"requirements": [{**r, "line": rq.render(r)} for r in reqs], "policy": policy, "policy_text": pl.policy_text(policy),
            "warnings": [f"{r['id']}: {m}" for r in reqs if (m := rq.check_vocab(r, c["env"]))],
            "router_plan": router_plan, "validation": val, "ready": val["ready"], "risks": risk,
            "patterns": [{"id": p, "title": PATTERNS[p][0], "snippet": PATTERNS[p][1]} for p in pats],
            "impact": pl.impact(c["env"], reqs, val["probes"])}


@app.post("/api/check")
def check(body: Base):
    c, reqs = _load(body)
    cur = _current(body, c)
    before = pl.validate(cur, c["env"], reqs)
    first = dg.diagnose(cur, c["env"], reqs, before["probes"])
    fix = dg.repair(cur, c["env"], reqs)
    return {"before": before, "causes": first, "steps": fix["steps"], "fixed_policy_text": pl.policy_text(fix["policy"]),
            "after": {k: fix["after"][k] for k in ("passed", "total", "ready", "failing")}, "regressions": fix["regressions"],
            "verified": fix["verified"], "risks": pl.risks(c["env"], reqs, cur), "feedback": sorted({x["product_note"] for s in fix["steps"] for x in s["causes"]})}


def _resolve(env: dict, text: str) -> dict:
    node = next((n for n in env["nodes"] if n["name"] == text), None)
    if node:
        return {"label": node["name"], "ip": node["ip"], "node": node["name"], "network": None}
    if text in env["hosts"]:
        h = env["hosts"][text]
        return {"label": text, "ip": h["ip"], "node": None, "network": h["network"]}
    try:
        ip = ipaddress.ip_address(text)
    except ValueError as exc:
        raise HTTPException(422, f"`{text}` is not a device, a host alias or an IP address") from exc
    host = next(((k, h) for k, h in env["hosts"].items() if h["ip"] == str(ip)), None)
    return {"label": text, "ip": str(ip), "node": None, "network": host[1]["network"] if host else None}


@app.post("/api/probe")
def probe(body: ProbeIn):
    c, reqs = _load(body)
    if body.use == "current":
        policy, env = _current(body, c), c["env"]
    else:
        policy, env, _ = pl.generate(c["env"], reqs)
    if not any(n["name"] == body.src for n in env["nodes"]):
        raise HTTPException(422, f"unknown source device `{body.src}`")
    d = _resolve(env, body.dst)
    res = nm.evaluate(policy, env, {"src": body.src, "dst_label": d["label"], "dst_ip": d["ip"], "dst_node": d["node"],
                                    "network": d["network"], "port": body.port})
    return res.as_dict()


@app.post("/api/explain")
def explain(body: ExplainIn, request: Request):
    c, reqs = _load(body)
    if body.kind == "impact":
        policy, env2, _ = pl.generate(c["env"], reqs)
        row = next((i for i in pl.impact(c["env"], reqs, pl.validate(policy, env2, reqs)["probes"]) if i["req"] == body.key), None)
        if row is None:
            raise HTTPException(404, "unknown requirement")
        ports = ",".join(map(str, row["ports"]))
        facts = (f"{row['who']} has {row['devices']} device(s) that will reach {row['reaches']} on port {ports}; "
                 f"{'every check passes' if row['ok'] else 'a check fails'}")
        template = (f"{row['who']}: {row['devices']} device(s) will be able to reach {row['reaches']} on port {ports}. "
                    f"{'Every simulated check passes.' if row['ok'] else 'At least one simulated check fails.'}")
    else:
        cur = _current(body, c)
        cause = next((x for x in dg.diagnose(cur, c["env"], reqs) if x["code"] == body.key), None)
        if cause is None:
            raise HTTPException(404, "that cause is not present")
        detail = ", ".join(f"{k} {v}" for k, v in cause.items() if k in ("router", "cidr", "network", "rule", "port", "tag", "ref"))
        facts = f"{cause['title']}; {detail}; {len(cause['probes'])} check(s) affected"
        template = f"{cause['title']} ({detail}). {len(cause['probes'])} simulated check(s) fail because of it."
    out = llm.narrate(facts, template, _visitor(request))
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded, "facts": facts}


@app.post("/api/extract")
def extract(body: Base, request: Request):
    c, reqs = _load(body)
    notes = {n["id"]: n["text"] for n in c["notes"]}
    ids = list(dict.fromkeys(r["note"] for r in reqs if r.get("note") in notes))[:6]
    visitor = _visitor(request)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda n: llm.map_note(n, notes[n], reqs, visitor), ids))
    return {"rows": rows, "agree": sum(r["status"] == "agrees" for r in rows), "total": len(rows)}


@app.get("/api/eval")
def run_eval():
    return ev.run()


@app.get("/api/library")
def library():
    used: dict[str, list[str]] = {p: [] for p in PATTERNS}
    for cid in data.CUSTOMERS:
        c = data.get(cid)
        reqs = rq.parse(c["requirements"])
        _, _, rp = pl.generate(c["env"], reqs)
        for p in pl.patterns(c["env"], reqs, rp):
            used[p].append(cid)
    return {"patterns": [{"id": k, "title": v[0], "snippet": v[1], "used_by": used[k]} for k, v in PATTERNS.items()]}
