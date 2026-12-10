from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Literal

import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from noderot import engine, evaluate, llm

HERE = Path(__file__).parent
app = FastAPI(title="node-rotation-promotion-desk")

Env = Literal["staging", "production"]


class Change(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=20)


class EnvChange(Change):
    env: Env


class Gate(Change):
    staging_digest: str = Field(default="", max_length=64)
    author: str = Field(default="release-bot", max_length=80)
    approver: str = Field(default="", max_length=80)
    hand_edit: bool = False


class Doc(BaseModel):
    yaml: str = Field(max_length=20_000)


def _fixes(requested: list[str]) -> list[str]:
    unknown = sorted(set(requested) - set(engine.known_fixes()))
    if unknown:
        raise HTTPException(422, f"unknown fix: {', '.join(unknown)[:200]}")
    return sorted(set(requested))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/environments")
def environments():
    return {env: engine.base_cluster(env).model_dump() for env in engine.ENVIRONMENTS}


@app.post("/api/change")
def change(c: Change):
    fixes = _fixes(c.fixes)
    envs = {}
    for env in engine.ENVIRONMENTS:
        cluster = engine.base_cluster(env)
        open_ids = {f.id for f in engine.findings(engine.apply_fixes(cluster, fixes))}
        envs[env] = {
            "cluster": cluster.cluster,
            "nodes": cluster.nodes,
            "findings": [{**asdict(f), "fixed": f.id not in open_ids} for f in engine.findings(cluster)],
            "before": engine.render_values(env, [], False),
            "after": engine.render_values(env, fixes, True),
        }
    return {"digest": engine.change_digest(fixes), "environments": envs}


@app.post("/api/rotate")
def rotate(c: EnvChange):
    fixes = _fixes(c.fixes)
    return {**engine.rotate(engine.apply_fixes(engine.base_cluster(c.env), fixes)).as_dict(), "env": c.env, "digest": engine.change_digest(fixes)}


@app.post("/api/naive")
def naive(c: EnvChange):
    return {**engine.naive(engine.apply_fixes(engine.base_cluster(c.env), _fixes(c.fixes))).as_dict(), "env": c.env}


@app.post("/api/promote")
def promote(g: Gate):
    fixes = _fixes(g.fixes)
    checks, digest = engine.promotion_gate(fixes, g.staging_digest, g.author, g.approver, g.hand_edit)
    allowed = all(c.ok for c in checks)
    out = {"digest": digest, "allowed": allowed, "checks": [asdict(c) for c in checks], "note": "simulated: no cluster is touched"}
    if allowed:
        out["commit"] = f"promote {digest}: envs/production/values.yaml (approved by {g.approver.strip()})"
        out["rotation"] = engine.rotate(engine.apply_fixes(engine.base_cluster("production"), fixes)).as_dict()
    return out


def facts_for(env: str, fixes: list[str]) -> tuple[str, str]:
    cluster = engine.apply_fixes(engine.base_cluster(env), fixes)
    open_findings = engine.findings(cluster)
    r = engine.rotate(cluster)
    lines = [f"Environment: {env}, {cluster.cluster}, {cluster.nodes} nodes to replace."]
    lines += [f"Open problem: {f.problem} Fix: {f.fix}." for f in open_findings] or ["Open problems: none, the change is ready for approval."]
    if not r.completed:
        lines.append(f"Result: the rotation stops after {r.nodes_replaced} of {r.nodes_total} nodes because {r.stuck_reason}.")
    elif r.clean:
        lines.append(f"Result: all {r.nodes_total} nodes are replaced with no outage and no errors.")
    else:
        hit = [f"{k} is down for {v} seconds" for k, v in r.outage_seconds.items()] + [f"{k} returns errors for {v} seconds" for k, v in r.error_seconds.items()]
        lines.append(f"Result: all nodes are replaced, but {', '.join(hit)}.")
    facts = " ".join(lines)
    result = lines[-1].removeprefix("Result: ")
    advice = f"Fix {len(open_findings)} open problem(s) in the change before approving." if open_findings else "Nothing is left to fix; it is ready for approval."
    return facts, f"For {env}: {result[0].upper()}{result[1:]} {advice}"


@app.post("/api/brief")
def brief(c: EnvChange, request: Request):
    facts, template = facts_for(c.env, _fixes(c.fixes))
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    clean = engine.rotate(engine.apply_fixes(engine.base_cluster(c.env), c.fixes)).clean
    names = [f.target for f in engine.findings(engine.apply_fixes(engine.base_cluster(c.env), c.fixes)) if f.target != "rotation"]
    return llm.explain(facts, template, visitor, max_tokens=90, must_mention=["no outage"] if clean else names)


@app.post("/api/analyze")
def analyze(doc: Doc):
    try:
        cluster = engine.Cluster(**yaml.safe_load(doc.yaml))
    except (yaml.YAMLError, ValidationError, TypeError, ValueError) as exc:
        raise HTTPException(422, str(exc)[:600]) from exc
    return {"findings": [asdict(f) for f in engine.findings(cluster)], "rotation": engine.rotate(cluster).as_dict()}


@app.get("/api/eval")
def run_eval():
    return evaluate.run()
