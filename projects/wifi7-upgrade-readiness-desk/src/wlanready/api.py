from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, llm

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="wifi7-upgrade-readiness-desk", docs_url=None, redoc_url=None)


class Choice(BaseModel):
    site: Literal["school", "warehouse", "clinic"]
    model: Literal["wifi6", "wifi6e", "wifi7"] = "wifi7"
    width: int = 160
    replace: list[str] = Field(default_factory=list, max_length=8)


class ProbeIn(BaseModel):
    site: Literal["school", "warehouse", "clinic"]
    source: str = Field(max_length=20)
    target: str = Field(max_length=20)


def _upgraded(c: Choice) -> set[str]:
    known = {s["name"] for s in data.SITES[c.site]["switches"]}
    if set(c.replace) - known:
        raise HTTPException(422, "unknown switch")
    return set(c.replace)


def _plan(c: Choice) -> dict:
    try:
        return engine.plan(c.site, c.model, c.width, _upgraded(c))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options():
    return {"sites": {k: {f: v[f] for f in ("name", "kind", "ask", "areas", "switches")} for k, v in data.SITES.items()},
            "models": {k: {"name": v["name"], "widths": list(v["widths"])} for k, v in data.AP_MODELS.items()}}


@app.post("/api/plan")
def plan(c: Choice):
    p = _plan(c)
    p["recommended"] = sorted(engine.recommended(c.site, c.model, c.width))
    p["compare"] = engine.compare(c.site)
    p["access"] = engine.access(c.site, c.model)
    p["config"] = engine.config(c.site, c.model)
    return p


@app.post("/api/probe")
def probe(body: ProbeIn):
    roles = {r["key"] for r in data.SITES[body.site]["roles"]}
    if body.source not in roles or body.target not in roles | set(data.RESOURCES):
        raise HTTPException(422, "unknown role or destination")
    return engine.probe(body.site, body.source, body.target)


@app.post("/api/rollout")
def rollout(c: Choice):
    _plan(c)
    return engine.rollout(c.site, c.model, c.width, _upgraded(c))


def _facts(c: Choice, p: dict) -> tuple[str, str, list[str]]:
    site = data.SITES[c.site]
    ap = data.AP_MODELS[c.model]["name"]
    bad = [f"{s['switch']} fails {', '.join(x['check'] for x in s['checks'] if not x['ok'])}" for s in p["switches"] if not s["ok"]]
    kept = [s["switch"] for s in p["switches"] if not s["replaced"] and s["ok"]]
    changed = sorted(set(p["replace"]) | set(p["failing"]))
    if not p["ready"]:
        verdict = "The current switches are not enough: " + "; ".join(bad) + "."
    elif p["replace"]:
        verdict = f"The current switches are not enough. The design passes once these are replaced: {', '.join(p['replace'])}."
    else:
        verdict = "The design passes every switch check with no switch replaced."
    keep = f"Keep {', '.join(kept)}." if kept else ""
    facts = "\n".join([f"Customer: {site['name']}.", f"Their request: {site['ask']}", f"Design: {p['radio']['aps']} units of the {ap} at {c.width} MHz.", verdict, keep])
    template = f"{site['name']}: the design uses {p['radio']['aps']} units of the {ap} at {c.width} MHz. {verdict} {keep}".strip()
    return facts, template, changed


@app.post("/api/summary")
def summary(c: Choice, request: Request):
    facts, template, changed = _facts(c, _plan(c))
    visitor = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
    return llm.summarize(facts, template, visitor, changed)
