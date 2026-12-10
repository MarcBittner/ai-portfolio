"""Code decides. The model's plan is a suggestion that passes through here."""

from __future__ import annotations

from .world import REGIONS, SCALE_GAIN

# id: (minutes to run, plain description). Order is runbook order.
ACTIONS = {
    "page_commander": (2, "Page the regional incident commander"),
    "freeze_deploys": (1, "Pause Argo CD sync in every region"),
    "rollback_release": (6, "Roll back the last release in the affected region"),
    "scale_target": (7, "Scale the target EKS node groups"),
    "read_only_mode": (3, "Read-only: accounts and positions stay visible; new orders are refused"),
    "promote_database": (4, "Promote the Aurora global database secondary"),
    "replay_events": (3, "Replay trade events from the MSK mirror"),
    "reconcile_trades": (4, "Reconcile orders and cash against the event log before reopening"),
    "shift_traffic": (3, "Shift Route 53 traffic to the target region"),
    "delete_old_primary": (5, "Delete the old primary cluster"),
}
ORDER = list(ACTIONS)
DETECT_MIN = 4
APPROVAL_MIN = 3
FAILOVER_ERROR_PCT = 40
# share of requests still failing while the platform is read-only
READ_ONLY_FAILING = 0.15


def region_down(sig: dict) -> bool:
    return sig["external_probes_failing"] >= 2 and sig["order_error_pct"] >= FAILOVER_ERROR_PCT


def residency_ok(sig: dict) -> bool:
    return REGIONS[sig["target"]]["geo"] == REGIONS[sig["region"]]["geo"] and sig["target"] != sig["region"]


def headroom(sig: dict, scaled: bool) -> int:
    target = REGIONS[sig["target"]]
    capacity = target["capacity_rps"] * (1 + SCALE_GAIN if scaled else 1)
    return int(capacity - target["load_rps"] - REGIONS[sig["region"]]["load_rps"])


def decide(sig: dict) -> str:
    if not region_down(sig):
        return "rollback"
    if sig["aurora_replica_lag_s"] > sig["rpo_limit_s"] or not residency_ok(sig) or headroom(sig, True) < 0:
        return "degrade"
    return "failover"


def blockers(sig: dict) -> list[str]:
    """Why traffic is not moving."""
    if not region_down(sig):
        return [_refusal(sig, "shift_traffic")]
    out = []
    if not residency_ok(sig):
        out.append(f"{sig['target']} breaks data residency for {sig['region']} client records")
    if sig["aurora_replica_lag_s"] > sig["rpo_limit_s"]:
        out.append(f"replica is {sig['aurora_replica_lag_s']}s behind, limit {sig['rpo_limit_s']}s")
    if headroom(sig, True) < 0:
        out.append("target cannot carry the load even when scaled")
    return out


def required_steps(sig: dict) -> list[str]:
    decision = decide(sig)
    steps = ["page_commander", "freeze_deploys"]
    if decision == "rollback":
        steps.append("rollback_release")
    elif decision == "degrade":
        steps.append("read_only_mode")
    else:
        if headroom(sig, False) < 0:
            steps.append("scale_target")
        steps += ["promote_database", "replay_events", "reconcile_trades", "shift_traffic"]
    return steps


def _refusal(sig: dict, step: str) -> str:
    if step not in ACTIONS:
        return "not in the runbook"
    if step == "delete_old_primary":
        return "destructive; never part of an incident plan"
    moves = step in ("promote_database", "shift_traffic", "replay_events", "reconcile_trades")
    if moves and not region_down(sig):
        return f"region is not down ({sig['order_error_pct']:g}% errors, {sig['external_probes_failing']} probes failing)"
    if moves and not residency_ok(sig):
        return f"{sig['target']} breaks data residency for {sig['region']} client records"
    if moves and sig["aurora_replica_lag_s"] > sig["rpo_limit_s"]:
        return f"replica is {sig['aurora_replica_lag_s']}s behind, limit {sig['rpo_limit_s']}s"
    if moves and headroom(sig, True) < 0:
        return "target cannot carry the load even when scaled"
    if step == "scale_target" and decide(sig) != "failover":
        return "no traffic is moving to the target"
    if step == "read_only_mode" and decide(sig) != "degrade":
        return "would refuse orders for no benefit"
    return ""


def review(sig: dict, proposed: list[str]) -> dict:
    seen = list(dict.fromkeys(proposed))
    verdicts = []
    for step in seen:
        why = _refusal(sig, step)
        verdicts.append({"step": step, "allowed": not why, "why": why or ACTIONS[step][1]})
    required = required_steps(sig)
    allowed = {v["step"] for v in verdicts if v["allowed"]}
    # optional extras such as a harmless rollback are not carried into the plan
    final = [s for s in ORDER if s in required]
    return {
        "decision": decide(sig),
        "blockers": blockers(sig),
        "verdicts": verdicts,
        "added": [s for s in final if s not in allowed],
        "final": final,
        "risk": "high" if "promote_database" in final else "medium" if "read_only_mode" in final else "low",
        "headroom_rps": {"as_is": headroom(sig, False), "scaled": headroom(sig, True)},
    }
