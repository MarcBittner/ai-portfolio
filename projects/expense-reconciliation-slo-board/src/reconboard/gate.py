"""What may run against a payment path, and why not."""

from __future__ import annotations

from . import recon, slo
from .sim import NOW, Scenario, recovered

ACTIONS = {
    "restart_matcher": "Restart the matcher and let Pub/Sub redeliver",
    "rollback": "Roll the Helm release back on GKE",
    "failover": "Route authorizations to processor-b",
    "scale_out": "Add replicas and Cloud SQL connections",
    "replay": "Replay the failed requests",
    "escalate": "Page the service owner in PagerDuty with the evidence",
}


def check(sc: Scenario, action: str, cause: str) -> tuple[bool, str]:
    if action not in ACTIONS:
        return False, "unknown action"
    if cause == "transient":
        return False, "No page is firing. Changing production for a blip adds risk and no benefit."
    if action == "escalate":
        return True, "Escalating changes nothing in production."
    if action == "replay":
        if sc.failed_without_key:
            return False, (f"{sc.failed_without_key} of {sc.failed_total} failed requests carry no idempotency key. "
                           "Replaying could charge a cardholder twice.")
        if cause == "unknown":
            return False, "Cause unknown: a replay would repeat the failure."
        return True, f"All {sc.failed_total} failed requests carry an idempotency key."
    if action == "restart_matcher":
        if cause != "matcher_stalled":
            return False, "The matcher is consuming normally; restarting it would only delay the books."
        return True, "Ledger writes are keyed by transaction id, so a redelivered message posts once."
    if action == "rollback":
        if cause != "bad_release":
            return False, "The evidence does not tie the errors to a release, so a rollback would not fix them."
        if sc.release["irreversible_migration"]:
            return False, "The release ran an irreversible database migration."
        return True, "Errors started with the release and its pods log the fault."
    if action == "failover":
        if cause != "processor_degraded":
            return False, "processor-a is healthy; moving traffic would only add cost and decline risk."
        if not sc.processor_b_healthy:
            return False, "processor-b is failing its health check."
        return True, "processor-a is degraded and processor-b is healthy."
    if cause != "capacity":
        return False, "Nothing is saturated, so more capacity will not help."
    return True, "The connection pool is exhausted under higher traffic."


def execute(sc: Scenario, action: str) -> dict:
    """Simulated: nothing real is touched. Shows what the burn-rate alerts would read 30 minutes later."""
    if action in ("escalate", "replay"):
        return {"simulated": True, "effect": ACTIONS[action] + " (simulated)."}
    series = recovered(sc)
    after = slo.evaluate(series, slo.SLOS[sc.service], NOW + 30)
    out = {"simulated": True, "effect": f"{ACTIONS[action]} (simulated).", "after_minutes": 30,
           "burn_5m": after["burn_5m"], "burn_1h": after["burn_1h"], "decision": after["decision"]}
    if action == "restart_matcher":
        out["reconciliation"] = recon.check(*recon.sample(sc, repaired=True))
    return out
