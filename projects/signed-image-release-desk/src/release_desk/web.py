from __future__ import annotations

import itertools
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evaluate, llm, policy, sign, triage
from .logs import LOGS
from .oci import ARCHES, build, compare

STATIC = Path(__file__).parent / "static"
KEY = sign.new_key()
app = FastAPI(title="signed-image-release-desk")
_clock = itertools.count(1_800_000_001)


class ReleaseIn(BaseModel):
    scenario: str


class DeliverIn(BaseModel):
    attack: str = "none"


class TriageIn(BaseModel):
    log: str = Field(max_length=4000)


class RetentionIn(BaseModel):
    keep_releases: int = Field(3, ge=1, le=10)
    dev_days: int = Field(14, ge=0, le=365)


def _release(scenario: str) -> dict:
    s = data.SCENARIOS[scenario]
    manifests, _, _ = data.seed_registry()
    version = policy.next_version([t for m in manifests for t in m["tags"]], "fix")
    layers = data.layers(version, s["sbom"])
    first = build(layers, pinned=s["pinned"], clock=next(_clock))
    second = build(layers, pinned=s["pinned"], clock=next(_clock))
    diffs = compare(first, second)
    findings = policy.lint(s["dockerfile"])
    vulns = policy.scan(s["sbom"])
    gates = [
        {"name": "lint", "ok": not any(f["blocks"] for f in findings),
         "detail": f"{len(findings)} finding(s)"},
        {"name": "reproducible", "ok": first.index_digest == second.index_digest,
         "detail": f"built twice, {len(diffs)} layer(s) differ"},
        {"name": "advisories", "ok": not any(v["blocks"] for v in vulns),
         "detail": f"{len(vulns)} match(es) in {len(s['sbom'])} packages"},
    ]
    published = all(g["ok"] for g in gates)
    envelope = sign.attest(KEY, first.index_digest, version, "3f9c2ab",
                           {"base": data.BASE}) if published else None
    return {"version": version, "gates": gates, "published": published,
            "tags": [version, version.rsplit(".", 1)[0]] if published else [],
            "digests": [first.index_digest, second.index_digest],
            "arches": {a: first.manifests[a] for a in ARCHES},
            "layers": first.layers["amd64"], "diffs": diffs, "findings": findings,
            "vulns": vulns, "sbom": s["sbom"], "dockerfile": s["dockerfile"],
            "provenance": envelope, "_image": first}


@app.get("/health")
def health():
    return {"status": "ok", "model_configured": llm.configured()}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options():
    return {"scenarios": {k: v["title"] for k, v in data.SCENARIOS.items()},
            "logs": [{"title": t, "log": log} for _, t, log in LOGS],
            "public_key": sign.public_pem(KEY)}


@app.post("/api/release")
def release(body: ReleaseIn):
    if body.scenario not in data.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    out = _release(body.scenario)
    out.pop("_image")
    return out


@app.post("/api/deliver")
def deliver(body: DeliverIn):
    good = _release("clean")
    image, envelope = good["_image"], good["provenance"]
    blobs, pulled = dict(image.blobs), image.index_digest
    if body.attack == "swapped-layer":
        blobs[image.layers["arm64"][-1]["digest"]] += b"implant"
    elif body.attack == "moved-tag":
        other = build(data.layers("6.6.6", data.CLEAN_SBOM))
        blobs, pulled = {**blobs, **other.blobs}, other.index_digest
    elif body.attack == "laptop-build":
        envelope = sign.attest(KEY, pulled, good["version"], "dirty", {},
                               builder="ci://developer-laptop")
    elif body.attack == "wrong-key":
        envelope = sign.attest(sign.new_key(), pulled, good["version"], "3f9c2ab", {})
    elif body.attack != "none":
        raise HTTPException(404, "unknown attack")
    checks = sign.verify(sign.public_pem(KEY), envelope, blobs, pulled)
    return {"admitted": all(c["ok"] for c in checks), "checks": checks, "digest": pulled}


@app.post("/api/retention")
def retention(body: RetentionIn):
    manifests, sites, _ = data.seed_registry()
    plan = policy.retention(manifests, sites, keep_releases=body.keep_releases,
                            dev_days=body.dev_days)
    gone = {p["digest"] for p in plan if p["action"] == "delete"}
    naive = set(policy.naive_untagged(manifests))
    return {"plan": plan, "delete": len(gone), "keep": len(plan) - len(gone),
            "broken": policy.broken_by(gone, manifests, sites),
            "naive": {"delete": len(naive),
                      "broken": policy.broken_by(naive, manifests, sites)}}


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "")


@app.post("/api/triage")
def triage_log(body: TriageIn, request: Request):
    if not body.log.strip():
        raise HTTPException(400, "paste a build log")
    return triage.triage(body.log, visitor=_visitor(request))


@app.get("/api/eval")
def run_eval():
    return evaluate.run()
