"""What may run against the live pipeline, and why not."""

from __future__ import annotations

from . import slo
from .sim import NOW, Scenario, recovered

ACTIONS = {
    "rollback": "Roll the EKS deployment back to the previous image",
    "failover": "Move radar-site-2 to its backup link",
    "scale_out": "Add orbit-fit workers",
    "replay": "Replay the late observations",
    "escalate": "Page the service owner with the evidence",
}


def check(sc: Scenario, action: str, cause: str) -> tuple[bool, str]:
    if action not in ACTIONS:
        return False, "unknown action"
    if cause == "transient":
        return False, "No page is firing. Changing production for a blip adds risk and no benefit."
    if action == "escalate":
        return True, "Escalating changes nothing in production."
    if action == "replay":
        if sc.late_without_id:
            return False, (f"{sc.late_without_id} of {sc.late_total} late observations carry no observation id. "
                           "Replaying could count one radar return twice and skew an orbit.")
        if cause == "unknown":
            return False, "Cause unknown: a replay would repeat the failure."
        return True, f"All {sc.late_total} late observations carry an id, so duplicates are dropped."
    if action == "rollback":
        if cause != "bad_release":
            return False, "The evidence does not tie the delay to a release, so a rollback would not fix it."
        if sc.release["irreversible_migration"]:
            return False, "The release ran an irreversible database migration."
        return True, "The delay started with the release and its pods log the fault."
    if action == "failover":
        if cause != "link_degraded":
            return False, "The primary link is healthy; moving it would only add cost and risk."
        if not sc.backup_link_healthy:
            return False, "The backup link is failing its health check."
        return True, "The primary link is losing packets and the backup is healthy."
    if cause != "capacity":
        return False, "Nothing is saturated, so more workers will not help."
    return True, "The worker pool is full under higher detection volume."


def execute(sc: Scenario, action: str) -> dict:
    """Simulated: nothing real is touched. Shows what the burn-rate alerts would read 30 minutes later."""
    if action in ("escalate", "replay"):
        return {"simulated": True, "effect": ACTIONS[action] + " (simulated)."}
    series = recovered(sc)
    after = slo.evaluate(series, slo.SLOS[sc.service], NOW + 30)
    return {"simulated": True, "effect": f"{ACTIONS[action]} (simulated).", "after_minutes": 30,
            "burn_5m": after["burn_5m"], "burn_1h": after["burn_1h"], "decision": after["decision"]}
