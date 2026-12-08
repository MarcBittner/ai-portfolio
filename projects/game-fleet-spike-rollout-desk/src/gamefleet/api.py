"""FastAPI app: simulate a spike plus rollout, let a model propose the policy, triage seeded incidents."""
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from gamefleet import __version__, gateway, llm, runbook, sim, tune
from gamefleet.incidents import BY_ID, INCIDENTS, offline_triage, verify

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="game-fleet-spike-rollout-desk", version=__version__)
PRESETS = {"naive": sim.NAIVE, "default": sim.Policy()}


class SimIn(BaseModel):
    scenario: str
    preset: str = "default"
    policy: dict | None = None


class ProposeIn(BaseModel):
    scenario: str
    goal: str = Field(default="Ship an update during the spike without killing a single live game, at the lowest cost", max_length=240)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class TriageIn(BaseModel):
    incident: str
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


def _scenario(name: str) -> str:
    if name not in sim.SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return name


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(sim.SCENARIOS), "incidents": len(INCIDENTS)}


@app.get("/api/config")
def config() -> dict:
    return {"llm_gateway": gateway.configured(), "scenarios": sim.SCENARIOS, "presets": {k: asdict(v) for k, v in PRESETS.items()},
            "bounds": {k: [lo, hi] for k, (lo, hi, _) in sim.BOUNDS.items()},
            "incidents": [{"id": i["id"], "title": i["title"]} for i in INCIDENTS]}


@app.post("/api/simulate")
def simulate(body: SimIn) -> dict:
    sc = _scenario(body.scenario)
    if body.policy is not None:
        pol, errs = sim.validate(body.policy)
        if errs:
            raise HTTPException(422, "; ".join(errs))
    else:
        pol = PRESETS.get(body.preset)
        if pol is None:
            raise HTTPException(404, "unknown preset")
    res = sim.run(sc, pol)
    return {"scenario": sc, "policy": asdict(pol), **res, "runbook": runbook.build(sc, pol, res)}


@app.post("/api/propose")
def propose(body: ProposeIn, req: Request) -> dict:
    sc = _scenario(body.scenario)
    base = sim.run(sc, PRESETS["default"])
    naive = sim.run(sc, sim.NAIVE)
    tuned = tune.best(sc)
    out = {"scenario": sc, "naive": {"policy": asdict(sim.NAIVE), **naive}, "default": {"policy": asdict(PRESETS["default"]), **base},
           "code_tuner": {"tried": tuned["tried"], **({"policy": tuned["policy"], **tuned["result"]} if tuned["found"] else {})},
           "proposal": {"source": "code_tuner", "tier": "offline", "label": "grid search in code, no model called"}}
    chosen = tuned.get("policy")
    if body.engine == "llm":
        r = llm.propose(body.goal, sim.SCENARIOS[sc], base, _visitor(req))
        if not r["ok"]:
            out["proposal"]["note"] = f"model unavailable ({r['error']}); showing the code tuner's policy"
        elif r["policy"] is None:
            out["proposal"]["note"] = f"model answer rejected: {'; '.join(r['errors'])}. Raw: {r['text'][:200]!r} (tier: {r['tier']}). Showing the code tuner's policy"
        else:
            chosen = asdict(r["policy"])
            res = sim.run(sc, r["policy"])
            out["proposal"] = {"source": "model", "tier": r["tier"], "label": r["label"], "raw": r["text"][:300]}
            out["model"] = {"policy": chosen, **res}
    if chosen is not None:
        pol, _ = sim.validate(chosen)
        res = out["model"] if "model" in out else {**out["code_tuner"]}
        out["runbook"] = runbook.build(sc, pol, res)
        out["proposal"]["policy"] = chosen
    return out


@app.get("/api/incident/{iid}")
def incident(iid: str) -> dict:
    inc = BY_ID.get(iid)
    if not inc:
        raise HTTPException(404, "unknown incident")
    return {"id": inc["id"], "title": inc["title"], "evidence": [{k: e[k] for k in ("id", "src", "text")} for e in inc["evidence"]]}


@app.post("/api/triage")
def triage(body: TriageIn, req: Request) -> dict:
    inc = BY_ID.get(body.incident)
    if not inc:
        raise HTTPException(404, "unknown incident")
    off = offline_triage(inc)
    ans = {"source": "offline", "tier": "offline", "label": "evidence signatures matched in code, no model called",
           "text": off["text"], **verify(inc, off["text"])}
    if body.engine == "llm":
        r = llm.triage(inc, _visitor(req))
        if not r["ok"]:
            ans["note"] = f"model unavailable ({r['error']}); showing the code answer"
        elif r["valid"]:
            ans = {"source": "model", "tier": r["tier"], "label": r["label"], "text": r["text"], **{k: r[k] for k in r if k in ("valid", "reason", "agrees", "agree_note", "decisive_cited")}}
        else:
            ans["note"] = f"model answer rejected: {r['reason']}. Rejected text: {r['text'][:300]!r} (tier: {r['tier']}). Showing the code answer"
    return {"answer": ans,
            "labelled_cause": inc["cause_label"], "labelled_fix": inc["fix"]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
