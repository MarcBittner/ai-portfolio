from datetime import date

from . import assistant, controls, replay
from .spec import ENVIRONMENTS, Spec, digest


def promote(s: Spec, current: str, evidence: dict[str, str], today: date) -> dict:
    """Move one environment up, or list what stops it. Results are recomputed, never trusted."""
    target = ENVIRONMENTS[min(ENVIRONMENTS.index(current) + 1, len(ENVIRONMENTS) - 1)]
    if target == current:
        return {"promoted": False, "environment": current, "blockers": ["Already in prod."]}
    blockers = []
    for name, run, label in (
        ("replay", replay.drill, "Replay drill"),
        ("assistant", assistant.regression, "Assistant regression tests"),
    ):
        if evidence.get(name) != digest(s):
            blockers.append(f"{label}: not run for this version of the request.")
        elif not run(s)["passed"]:
            blockers.append(f"{label}: failing.")
    for f in controls.findings(s, today):
        if target == "prod" or f["severity"] == "high":
            blockers.append(f"{f['id']} ({f['severity']}): {f['control']}.")
    ok = not blockers
    return {"promoted": ok, "environment": target if ok else current, "blockers": blockers}
