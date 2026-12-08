"""Reproducible eval: 3 goals x 4 app versions, four ways of operating the screen.

  cold-exact   plan, then ground by exact name only (no healing)
  cold-heal    plan, then ground with semantic match + menu expansion
  stale-pixels replay the recipe learned on the base layout by coordinates alone
  replay-heal  replay with verification, falling back to perception and repair
"""
from __future__ import annotations

import copy
import sys

from desktop_sandbox import agent, world
from desktop_sandbox.service import Service

MODES = ("cold-exact", "cold-heal", "stale-pixels", "replay-heal")
GATE = {"cold-exact": 6, "cold-heal": 12, "stale-pixels": 3, "replay-heal": 12}


def _cold(svc: Service, variant: str, gid: str, heal: bool) -> agent.Run:
    s = svc.create_screen("eval", "disposable", variant)
    steps, src, _ = agent.make_plan(agent.GOALS[gid]["text"], False)
    run = agent.new_run(s, agent.GOALS[gid]["text"], steps, src, gid=gid, heal=heal)
    return agent.run_to_end(run)


def _replay(svc: Service, recipe: list[dict], variant: str, gid: str, heal: bool) -> agent.Run:
    s = svc.create_screen("eval", "disposable", variant)
    run = agent.new_run(s, agent.GOALS[gid]["text"], copy.deepcopy(recipe),
                        {"by": "cache", "tier": "offline", "label": "eval"}, gid=gid,
                        heal=heal, replay=True, pixel_only=not heal)
    return agent.run_to_end(run)


def run_eval() -> dict:
    svc = Service(":memory:")
    cases = []
    base_cold = {}
    for gid in agent.GOALS:
        r = _cold(svc, "base", gid, True)
        assert r.status == "done", (gid, r.events[-1])
        base_cold[gid] = r
    for variant in world.VARIANTS:
        for gid in agent.GOALS:
            runs = {
                "cold-exact": _cold(svc, variant, gid, False),
                "cold-heal": _cold(svc, variant, gid, True),
                "stale-pixels": _replay(svc, base_cold[gid].steps, variant, gid, False),
                "replay-heal": _replay(svc, base_cold[gid].steps, variant, gid, True),
            }
            for mode, r in runs.items():
                cases.append({"variant": variant, "goal": gid, "mode": mode, "ok": r.status == "done",
                              "perceptions": r.stats["perceptions"], "repairs": len(r.repairs),
                              "pixel_hits": r.stats["pixel_hits"]})
    table = {m: {"passed": sum(c["ok"] for c in cases if c["mode"] == m),
                 "total": sum(1 for c in cases if c["mode"] == m),
                 "by_variant": {v: sum(c["ok"] for c in cases if c["mode"] == m and c["variant"] == v)
                                for v in world.VARIANTS}} for m in MODES}
    warm = [_replay(svc, base_cold[g].steps, "base", g, True) for g in agent.GOALS]
    cold_p = sum(r.stats["perceptions"] for r in base_cold.values())
    warm_p = sum(r.stats["perceptions"] for r in warm)
    return {"modes": table, "cases": cases,
            "repeat_run": {"cold_perceptions": cold_p, "warm_perceptions": warm_p,
                           "cold_planning_calls": len(base_cold), "warm_planning_calls": 0,
                           "warm_all_ok": all(r.status == "done" for r in warm)},
            "gate": {m: GATE[m] for m in MODES},
            "gate_ok": all(table[m]["passed"] == GATE[m] for m in MODES)}


def main() -> int:
    r = run_eval()
    print(f"{'mode':14}" + "".join(f"{v:>9}" for v in world.VARIANTS) + "   total")
    for m in MODES:
        t = r["modes"][m]
        print(f"{m:14}" + "".join(f"{t['by_variant'][v]:>7}/3" for v in world.VARIANTS)
              + f"   {t['passed']}/{t['total']}")
    rr = r["repeat_run"]
    print(f"repeat run on the same layout: perceptions {rr['cold_perceptions']} -> {rr['warm_perceptions']}, "
          f"planning calls {rr['cold_planning_calls']} -> {rr['warm_planning_calls']}")
    print("gate:", "PASS" if r["gate_ok"] else "FAIL")
    return 0 if r["gate_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
