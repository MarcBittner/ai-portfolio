from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import assistant, evaluate, geo, mmm

STATIC = Path(__file__).parent / "static"
MODEL_CALLS_PER_VISITOR = 12

app = FastAPI(title="marketing-incrementality-readout", docs_url=None, redoc_url=None)
_calls: Counter[str] = Counter()
_eval_cache: dict = {}


def _visitor(request: Request) -> str:
    v = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return v.split(",")[0].strip()


def _budget(request: Request) -> str:
    v = _visitor(request)
    if _calls[v] >= MODEL_CALLS_PER_VISITOR:
        raise HTTPException(429, "model-call limit reached for this visitor")
    _calls[v] += 1
    return v


def _scenario(name: str) -> dict:
    if name not in geo.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return geo.SCENARIOS[name]


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": [{"id": k, "title": v["title"], "blurb": v["blurb"], "geos": v["geos"],
                           "pre": v["pre"], "post": v["post"], "weekly_spend": v["weekly_spend"],
                           "platform_roas": v["platform_roas"]} for k, v in geo.SCENARIOS.items()]}


@app.get("/api/geotest")
def geotest(scenario: str, seed: int = 1):
    scn = _scenario(scenario)
    panel = geo.make_panel(scn, seed % 10_000)
    res = geo.analyze(panel)
    treated = set(panel["treated"])
    pre = panel["pre"]
    n_t, n_c = len(treated), len(panel["revenue"]) - len(treated)
    res["series"] = {
        "treated": [sum(panel["revenue"][i][w] for i in treated) / n_t for w in range(pre + panel["post"])],
        "control": [sum(panel["revenue"][i][w] for i in range(len(panel["revenue"])) if i not in treated) / n_c
                    for w in range(pre + panel["post"])],
    }
    res.update(scenario=scenario, channel=scn["channel"], platform_roas=scn["platform_roas"])
    return res


class ReadoutIn(BaseModel):
    scenario: str
    seed: int = 1


@app.post("/api/geotest/readout")
def geo_readout(body: ReadoutIn, request: Request):
    scn = _scenario(body.scenario)
    res = geo.analyze(geo.make_panel(scn, body.seed % 10_000))
    facts = assistant.geo_facts(res, scn["platform_roas"], scn["channel"])
    return assistant.readout(facts, assistant.template_readout(res, scn["platform_roas"], scn["channel"]),
                             _budget(request), verdict=res["verdict"])


@app.get("/api/mmm")
def mix(seed: int = 1):
    return mmm.analyze(mmm.make_series(seed % 10_000))


@app.post("/api/mmm/readout")
def mix_readout(request: Request, seed: int = 1):
    res = mmm.analyze(mmm.make_series(seed % 10_000))
    best = max(res["channels"], key=lambda c: c["mroas"])["label"]
    worst = min(res["channels"], key=lambda c: c["mroas"])["label"]
    return assistant.readout(assistant.mmm_facts(res), assistant.template_mmm(res), _budget(request), (best, worst))


class DesignIn(BaseModel):
    question: str = Field(min_length=5, max_length=300)


@app.post("/api/design")
def design(body: DesignIn, request: Request):
    out = assistant.design(body.question, _budget(request))
    if out["needs_power_check"]:
        out["power"] = [{"geos": g, "post_weeks": w, "mde": geo.design_mde(g, 12, w)}
                        for g in (8, 12, 20) for w in (4, 8)]
    return out


@app.get("/api/eval")
def run_eval():
    if not _eval_cache:
        _eval_cache.update(evaluate.run())
    return _eval_cache
