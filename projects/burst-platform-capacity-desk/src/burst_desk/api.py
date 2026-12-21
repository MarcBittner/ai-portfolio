from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse

from . import capacity, ci, iac

app = FastAPI(title="burst-platform-capacity-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"

SCENARIOS = {"normal": 1.0, "payday": 4.0, "flash-sale": 9.0, "outage-retry-storm": 14.0}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/scenarios")
def scenarios():
    return {"scenarios": SCENARIOS, "baseline_rps": capacity.BASELINE_RPS}


@app.get("/api/burst")
def burst(scenario: str = Query("payday"), multiplier: float | None = Query(None, ge=0.5, le=30)):
    m = multiplier if multiplier is not None else SCENARIOS.get(scenario, 4.0)
    cfg = deepcopy(capacity.PLATFORM)
    before = capacity.evaluate(cfg, m)
    changes = capacity.plan(cfg, m)
    after = capacity.evaluate(capacity.apply_plan(cfg, m), m)
    unresolved = [r["label"] for r in after["stages"] if r["utilisation"] >= capacity.SATURATED]
    advice = ("Add load shedding and per-client retry budgets at the edge: " + ", ".join(unresolved)
              + " stay saturated at the configured scaling limits.") if unresolved else ""
    return {"before": before, "changes": changes, "after": after, "unresolved": unresolved, "advice": advice}


@app.post("/api/spec")
def spec(s: iac.ServiceSpec):
    checks = iac.check(s)
    ok = all(c["ok"] for c in checks)
    tf, pu = iac.terraform(s), iac.pulumi(s)
    return {"ok": ok, "checks": checks, "terraform": tf, "pulumi": pu, "expands_to": iac.expansion(s),
            "owner_writes_lines": len(s.model_dump_json(indent=1).splitlines()),
            "platform_owns_resources": len(iac.expansion(s))}


@app.get("/api/ci")
def pipeline(shard_target: float = Query(3.0, ge=1, le=10), cache: bool = True):
    return ci.optimise(shard_target, cache)
