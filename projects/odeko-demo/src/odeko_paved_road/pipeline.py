"""Simulated pipeline timeline and per-environment Argo CD tiles."""

from __future__ import annotations

from odeko_paved_road import generate
from odeko_paved_road.presets import ENVS

_BUILD = {"go": 48, "node": 71, "python": 55}


def stages(s: dict) -> list[dict]:
    plan = 38 + (14 if s["db"] else 0) + (6 if s["queue"] else 0)
    rows = [("build", _BUILD[s["language"]]), ("scan", 29), ("push", 17), ("plan", plan),
            ("argo sync", 41)]
    return [{"stage": n, "seconds": sec, "status": "passed"} for n, sec in rows]


def tiles(s: dict, burn: float | None = None) -> list[dict]:
    out = []
    for env in ENVS:
        degraded = env == "prod" and burn is not None and burn > 1
        out.append({
            "env": env, "app": f"{s['name']}-{env}", "sync": "Synced",
            "health": "Degraded" if degraded else "Healthy",
            "revision": generate.revision(s, env),
        })
    return out


def view(s: dict, burn: float | None = None) -> dict:
    st = stages(s)
    return {"simulated": True, "stages": st, "total_seconds": sum(x["seconds"] for x in st),
            "tiles": tiles(s, burn), "plan": generate.plan_render(s)}
