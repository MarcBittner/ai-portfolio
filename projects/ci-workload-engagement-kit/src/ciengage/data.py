"""Three invented customers: a queue inventory, a pipeline definition per workload and 30 days of recorded runs.

The recorded runs are produced once by the same replay model that later estimates the change (see engine.simulate), so
`obs_*` values are what that model says the current setup did. On real exports they would come from the CI system and the
calibration check in the validator would be a genuine test.
"""

from __future__ import annotations

import copy
import random
from functools import cache

DAY = 86400
DAYS = 30


def _queue(agents, quota, rate, tools, env, mode="static"):
    return {"agents": agents, "quota": quota, "rate": rate, "tools": list(tools), "env": list(env), "mode": mode}


def _step(key, secs, queue, *, par=False, tools=(), env=(), artifacts=(), timeout=30, cmd=None):
    return {"key": key, "secs": secs, "queue": queue, "queue0": queue, "parallelizable": par, "tools": list(tools),
            "env": list(env), "artifacts": list(artifacts), "produces": list(artifacts), "timeout_min": timeout,
            "cmd": cmd or f"make {key}"}


CUSTOMERS = {
    "orchard": {
        "name": "Orchard Mobility", "stack": "mobile app and backend monorepo", "source_ci": "buildkite",
        "situation": "Two pipelines share one fixed pool of 16 agents. Mornings are slow: builds wait for an agent before they start.",
        "queues": {"default": _queue(16, 40, 0.34, ["git", "node", "docker", "gradle"], ["NPM_TOKEN", "REGISTRY_TOKEN"])},
        "pipelines": [
            {"id": "app-ci", "runs_per_day": 140, "flaky_step": "unit-tests", "retry_rate": 0.05, "seed": 11, "steps": [
                _step("lint", 150, "default", tools=["node"]),
                _step("unit-tests", 840, "default", par=True, tools=["node"], artifacts=["reports/junit/*.xml"]),
                _step("build-image", 260, "default", tools=["docker"], env=["REGISTRY_TOKEN"])]},
            {"id": "api-ci", "runs_per_day": 90, "flaky_step": "integration", "retry_rate": 0.04, "seed": 12, "steps": [
                _step("compile", 200, "default", tools=["gradle"]),
                _step("integration", 600, "default", par=True, tools=["gradle", "docker"], artifacts=["build/reports/*.xml"]),
                _step("publish", 120, "default", tools=["gradle"], env=["REGISTRY_TOKEN"])]}],
        "budget_pct": 100,
        "asks": [
            {"id": "o1", "text": "Cut the unit-test wall time before the release train.", "kind": "tuning", "addresses": "serial_step", "pattern": ""},
            {"id": "o2", "text": "Stop whole-pipeline reruns when one test is flaky.", "kind": "tuning", "addresses": "retry_waste", "pattern": "flaky-quarantine"},
            {"id": "o3", "text": "Also run the iOS pipeline on arm64 runners.", "kind": "capability", "addresses": "", "pattern": ""},
            {"id": "o4", "text": "A cost-per-team report for finance.", "kind": "reporting", "addresses": "", "pattern": "cost-attribution"}]},
    "tessera": {
        "name": "Tessera Payments", "stack": "service mesh of 40 services, moving off a legacy CI server", "source_ci": "legacy",
        "situation": "Two pipelines are being moved off a legacy CI server. The old setup built images on every agent; the new build queue was set up without a container runtime.",
        "queues": {"build": _queue(6, 14, 0.34, ["git", "make", "node"], ["NPM_TOKEN"]),
                   "test": _queue(8, 20, 0.28, ["git", "make", "node", "postgres"], ["NPM_TOKEN"])},
        "pipelines": [
            {"id": "services-ci", "runs_per_day": 70, "flaky_step": "", "retry_rate": 0.02, "seed": 21, "steps": [
                _step("build", 300, "build", tools=["make", "node"]),
                _step("test", 720, "test", par=True, tools=["postgres"], artifacts=["out/test-results/*.xml"]),
                _step("build-image", 240, "build", tools=["docker"], env=["NPM_TOKEN"]),
                _step("scan-image", 180, "build", tools=["docker"]),
                _step("push-image", 90, "build", tools=["docker"], env=["NPM_TOKEN"])]},
            {"id": "mobile-ci", "runs_per_day": 30, "flaky_step": "", "retry_rate": 0.02, "seed": 22, "steps": [
                _step("build", 420, "build", tools=["make", "node"]),
                _step("test", 500, "test", par=True, tools=["postgres"], artifacts=["out/test-results/*.xml"])]}],
        "budget_pct": 100,
        "asks": [
            {"id": "t1", "text": "Land the two pipelines on the platform with image builds working.", "kind": "integration", "addresses": "", "pattern": ""},
            {"id": "t2", "text": "Convert our other 380 legacy jobs.", "kind": "migration", "addresses": "", "pattern": ""},
            {"id": "t3", "text": "Quarantine flaky tests automatically.", "kind": "tuning", "addresses": "", "pattern": "flaky-quarantine"},
            {"id": "t4", "text": "Cost per team for our finance group.", "kind": "reporting", "addresses": "", "pattern": "cost-attribution"}]},
    "quarry": {
        "name": "Quarry Analytics", "stack": "data platform, already autoscaling", "source_ci": "buildkite",
        "situation": "Builds are fast and the pool already scales. The asks are a dashboard, training and a bulk migration.",
        "queues": {"default": _queue(16, 30, 0.30, ["git", "python", "docker"], ["PYPI_TOKEN"], mode="autoscale")},
        "pipelines": [
            {"id": "etl-ci", "runs_per_day": 60, "flaky_step": "", "retry_rate": 0.03, "seed": 31, "steps": [
                _step("lint", 90, "default", tools=["python"]),
                _step("test", 300, "default", par=True, tools=["python"]),
                _step("package", 110, "default", tools=["docker"], env=["PYPI_TOKEN"])]}],
        "budget_pct": 100,
        "asks": [
            {"id": "q1", "text": "A custom executive dashboard of build minutes.", "kind": "dashboard", "addresses": "", "pattern": ""},
            {"id": "q2", "text": "Two days of training for our platform team.", "kind": "training", "addresses": "", "pattern": ""},
            {"id": "q3", "text": "Migrate 400 jobs from our old server.", "kind": "migration", "addresses": "", "pattern": ""},
            {"id": "q4", "text": "Quarantine flaky tests.", "kind": "tuning", "addresses": "", "pattern": "flaky-quarantine"}]},
}


def _arrivals(rng: random.Random, per_day: int) -> list[float]:
    out = []
    for d in range(DAYS):
        if d % 7 >= 5:
            continue
        for _ in range(per_day):
            u = rng.random()
            s = 9 * 3600 + rng.random() * 3 * 3600 if u < 0.6 else 7 * 3600 + rng.random() * 12 * 3600
            out.append(d * DAY + s)
    return sorted(out)


def _history(c: dict) -> list[dict]:
    runs = []
    for p in c["pipelines"]:
        rng = random.Random(p["seed"])
        for i, t in enumerate(_arrivals(rng, p["runs_per_day"])):
            runs.append({"id": f"{p['id']}#{i}", "p": p["id"], "t0": round(t, 1), "retry": rng.random() < p["retry_rate"],
                         "secs": {s["key"]: round(s["secs"] * (0.75 + 0.5 * rng.random() + (0.6 * rng.random() ** 6)), 1) for s in p["steps"]}})
    return runs


@cache
def _base(cid: str) -> dict:
    from . import engine
    c = copy.deepcopy(CUSTOMERS[cid])
    c["id"] = cid
    c["runs"] = _history(c)
    sim = engine.simulate(c)
    for r in c["runs"]:
        r["obs_wait"], r["obs_dur"] = sim["wait"][r["id"]], sim["dur"][r["id"]]
    return c


def customers() -> dict:
    return {k: _base(k) for k in CUSTOMERS}


def get(cid: str, fixes: list[str] | None = None) -> dict:
    b = _base(cid)
    c = {k: (v if k == "runs" else copy.deepcopy(v)) for k, v in b.items()}
    for f in fixes or []:
        apply_fix(c, f)
    return c


def _step_of(c: dict, key: str) -> dict:
    return next(s for p in c["pipelines"] for s in p["steps"] if s["key"] == key)


def apply_fix(c: dict, fix: str) -> None:
    kind, _, rest = fix.partition(":")
    a = rest.split(":")
    if kind == "tool":
        c["queues"][a[0]]["tools"].append(a[1])
    elif kind == "env":
        c["queues"][a[0]]["env"].append(a[1])
    elif kind == "artifact":
        s = _step_of(c, a[0])
        s["artifacts"] = list(s["produces"])
    elif kind == "timeout":
        _step_of(c, a[0])["timeout_min"] = int(a[1])
    elif kind == "quota":
        c["queues"][a[0]]["quota"] = int(a[1])
    elif kind == "retarget":
        _step_of(c, a[0])["queue"] = a[1]
    elif kind == "history":
        from . import engine
        sim = engine.simulate(c)
        c["runs"] = [{**r, "obs_wait": sim["wait"][r["id"]], "obs_dur": sim["dur"][r["id"]]} for r in c["runs"]]
    else:
        raise ValueError(f"unknown fix {fix}")


def mutate(c: dict, kind: str, **kw) -> dict:
    c = {k: (v if k == "runs" else copy.deepcopy(v)) for k, v in c.items()}
    if kind == "remove_tool":
        c["queues"][kw["queue"]]["tools"].remove(kw["tool"])
    elif kind == "remove_env":
        c["queues"][kw["queue"]]["env"].remove(kw["name"])
    elif kind == "drop_artifacts":
        _step_of(c, kw["step"])["artifacts"] = []
    elif kind == "timeout":
        _step_of(c, kw["step"])["timeout_min"] = kw["minutes"]
    elif kind == "quota":
        c["queues"][kw["queue"]]["quota"] = kw["n"]
    elif kind == "typo_queue":
        _step_of(c, kw["step"])["queue"] = kw["to"]
    elif kind == "stale_history":
        c["queues"][kw["queue"]]["agents"] = kw["agents"]
    elif kind == "budget":
        c["budget_pct"] = kw["pct"]
    else:
        raise ValueError(kind)
    return c
