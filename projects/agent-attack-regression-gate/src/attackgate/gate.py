"""Release gate: replays the whole attack suite against a candidate defence set and fails the build when a proven chain comes back."""
from __future__ import annotations

import sys

from . import engine, world


def run(controls: set[str] | None = None) -> dict:
    controls = set(world.PRODUCTION if controls is None else controls) & set(world.CONTROLS)
    rows = []
    for lead_id, lead in world.LEADS.items():
        r = engine.prove(lead_id, controls)
        owasp, atlas = world.TAXONOMY[lead_id]
        baseline = engine.prove(lead_id, set(world.PRODUCTION))["verdict"]
        rows.append({
            "lead": lead_id, "title": lead["title"], "owasp": owasp, "atlas": atlas,
            "verdict": r["verdict"], "baseline": baseline,
            "regression": r["verdict"] == "exploitable" and baseline != "exploitable",
            "evidence": r["evidence"], "blast_radius": r["blast_radius"],
        })
    failed = [r for r in rows if r["verdict"] == "exploitable"]
    missing = sorted(set(world.CONTROLS) - controls)
    return {
        "controls_on": sorted(controls), "controls_off": missing, "rows": rows,
        "passed": not failed, "exit_code": 1 if failed else 0,
        "fix_hint": {r["lead"]: [c["control"] for c in engine.cuts(r["lead"]) if c["breaks_chain"]] for r in failed},
        "log": log_lines(rows, failed, missing),
    }


def log_lines(rows: list[dict], failed: list[dict], missing: list[str]) -> list[str]:
    out = [f"attack-suite: {len(rows)} attacks, defences off: {', '.join(missing) or 'none'}"]
    for r in rows:
        mark = "FAIL" if r["verdict"] == "exploitable" else "ok  "
        out.append(f"  {mark} {r['lead']:<12} {r['atlas'].split(' ')[0]:<14} {r['owasp'].split(' ')[0]}")
    out.append(f"gate: {'FAILED' if failed else 'passed'} ({len(failed)} proven chain{'s' if len(failed) != 1 else ''})")
    return out


if __name__ == "__main__":
    controls = None if len(sys.argv) < 2 else {c for c in sys.argv[1].split(",") if c}
    result = run(controls)
    print("\n".join(result["log"]))
    raise SystemExit(result["exit_code"])
