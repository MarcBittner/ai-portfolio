from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import policy, release
from .data import REPOS

STATIC = Path(__file__).parent / "static"
BY_NAME = {r["name"]: r for r in REPOS}
CONTROL_IDS = {c[0] for c in release.CONTROLS}

app = FastAPI(title="Release chain evidence board")


class State(BaseModel):
    """Everything a visitor changed. The server stores nothing."""

    mode: Literal["enforce", "audit"] = "enforce"
    fixes: dict[str, list[str]] = Field(default_factory=dict)
    tamper: dict[str, Literal["swap_image", "laptop_signature", "edit_sbom"]] = Field(default_factory=dict)
    exceptions: dict[str, dict[str, int]] = Field(default_factory=dict)


def evaluate(repo: dict, state: State) -> dict:
    name = repo["name"]
    built = release.build(repo, set(state.fixes.get(name, [])) & CONTROL_IDS, state.tamper.get(name))
    exceptions = state.exceptions.get(name, {})
    checks = release.verify(built, exceptions)
    failed = sum(not c["ok"] for c in checks)
    verdict = "ships" if not failed else ("blocked" if state.mode == "enforce" else "warned")
    return {
        "name": name, "platform": repo["platform"], "team": repo["team"], "image": built["image"][:12],
        "checks": checks, "failed": failed, "verdict": verdict, "slsa": release.slsa_level(built),
        "advisories": release.advisories_for(built["deps"]),
        "exceptions": exceptions, "tamper": state.tamper.get(name), "_built": built,
    }


def public(row: dict) -> dict:
    return {k: v for k, v in row.items() if k != "_built"}


def find(name: str) -> dict:
    if name not in BY_NAME:
        raise HTTPException(404, "unknown repository")
    return BY_NAME[name]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/estate")
def estate(state: State):
    rows = [public(evaluate(r, state)) for r in REPOS]
    return {
        "rows": rows,
        "tampers": release.TAMPERS,
        "totals": {v: sum(r["verdict"] == v for r in rows) for v in ("ships", "warned", "blocked")},
    }


@app.post("/api/evidence/{name}")
def evidence(name: str, state: State):
    row = evaluate(find(name), state)
    built = row["_built"]
    return {
        "repository": name, "image_sha256": built["image"], "commit": built["commit"], "policy_mode": state.mode,
        "verdict": row["verdict"], "slsa_build_level": row["slsa"], "checks": row["checks"],
        "exceptions_days_left": row["exceptions"], "sbom": built["sbom"],
        "attestations": built["attestations"], "build_public_key": release.signing.public_pem(),
    }


@app.get("/api/policy.yaml", response_class=PlainTextResponse)
def kyverno(mode: Literal["enforce", "audit"] = "enforce"):
    return policy.kyverno(mode)


@app.get("/api/pipeline/{name}", response_class=PlainTextResponse)
def pipeline(name: str):
    return policy.pipeline(find(name)["platform"])
