"""Release gate: the candidate prompt runs every brief; any step that passed before and fails now blocks it."""
from __future__ import annotations

from .agent import STEPS, Config, run
from .data import BRIEFS


def suite(config: Config, ids: list[str] | None = None, visitor: str = "") -> dict[str, dict]:
    return {i: run(i, config, visitor) for i in (ids or [b.id for b in BRIEFS])}


def compare(base: dict[str, dict], cand: dict[str, dict]) -> dict:
    rows, regressions = [], []
    steps = {s: {"before": 0, "after": 0} for s in STEPS}
    for brief_id, result in cand.items():
        cells = {}
        for s in STEPS:
            was, now = base[brief_id]["scores"][s], result["scores"][s]
            steps[s]["before"] += was["pass"]
            steps[s]["after"] += now["pass"]
            cells[s] = {"pass": now["pass"], "regressed": was["pass"] and not now["pass"], "why": now["why"]}
            if cells[s]["regressed"]:
                regressions.append({"brief": brief_id, "step": s, "why": now["why"]})
        rows.append({"brief": brief_id, "advertiser": result["brief"]["advertiser"], "steps": cells})
    return {"release": "blocked" if regressions else "ship", "regressions": regressions, "steps": steps, "briefs": len(rows), "rows": rows}
