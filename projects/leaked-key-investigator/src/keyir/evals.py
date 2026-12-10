"""Did each investigator reach the right conclusion? Every miss is listed so it can be kept as a test case."""
from __future__ import annotations

from . import world
from .investigate import AGENTS, investigate, test_containment


def grade(case: str, result: dict) -> dict:
    real = {e["id"] for e in world.CASES[case]["events"] if e["truth"]}
    found = {e["id"] for e in result["timeline"]}
    contained = test_containment(case, {s["step"] for s in result["plan"]})["contained"]
    verdict_ok = result["verdict"] == world.CASES[case]["verdict"]
    missed, wrong = sorted(real - found), sorted(found - real)
    return {"case": case, "name": world.CASES[case]["name"], "verdict": result["verdict"], "verdict_ok": verdict_ok,
            "missed": missed, "wrong": wrong, "found": len(real & found), "real": len(real), "contained": contained,
            "passed": verdict_ok and not missed and not wrong and contained}


def run() -> list[dict]:
    out = []
    for key, agent in AGENTS.items():
        rows = [grade(c, investigate(c, key)) for c in world.CASES]
        out.append({"agent": key, "name": agent["name"], "passed": sum(r["passed"] for r in rows), "total": len(rows), "rows": rows})
    return out
