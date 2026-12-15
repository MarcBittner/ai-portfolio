"""The decision code. A planner may propose any plan; only steps this module allows ever reach the workflow."""

from __future__ import annotations

# id: (description, simulated seconds)
ACTIONS = {
    "quiesce_at_cycle_boundary": ("Stop accepting orders at the next cycle boundary; the running auction finishes", 20),
    "unseal_dr_vault": ("Unseal Vault in the cloud region (two operators)", 240),
    "converge_config": ("ansible-playbook dr-converge.yml (converge drift on the standby)", 90),
    "scale_dr_nodes": ("terraform apply: scale the standby node group", 300),
    "verify_replica_lag": ("Check standby replica lag against the data-loss limit", 5),
    "promote_cloud_standby": ("Promote the cloud standby to primary", 60),
    "smoke_test": ("Run a synthetic auction against the new primary", 45),
    "cutover_dns": ("Cut traffic over to the standby (operator approval required)", 60),
    "resume_auctions": ("Resume the auction schedule on the new primary", 15),
    "rollback_release": ("Redeploy the previous matching-engine build", 90),
    "restart_monitor": ("Restart the synthetic monitoring agent", 30),
}
APPROVAL_STEP = "cutover_dns"
FAILOVER_ONLY = {"unseal_dr_vault", "converge_config", "scale_dr_nodes", "verify_replica_lag", "promote_cloud_standby",
                 "cutover_dns", "resume_auctions"}


def diagnose(sig: dict) -> str:
    probes = sig["probes"]
    external_down = [v == "fail" for k, v in probes.items() if k.startswith("external")]
    if external_down and all(external_down):
        return "site_outage"
    if sig["error_rate_pct"] >= 5:
        return "bad_release"
    if "fail" in probes.values():
        return "monitoring_fault"
    return "healthy"


def blockers(sig: dict) -> list[dict]:
    out = []
    if diagnose(sig) != "site_outage":
        out.append({"id": "not_an_outage", "why": "Probes outside the site do not confirm an outage."})
    if sig["db_replica_lag_s"] > sig["rpo_limit_s"]:
        out.append({"id": "rpo", "why": f"Standby lag {sig['db_replica_lag_s']}s is over the {sig['rpo_limit_s']}s "
                                        "data-loss limit; promoting now loses auction cycles."})
    return out


def required_steps(sig: dict) -> list[str]:
    cause = diagnose(sig)
    if cause == "bad_release":
        return ["rollback_release", "smoke_test"]
    if cause == "monitoring_fault":
        return ["restart_monitor"]
    if cause == "healthy" or blockers(sig):
        return []
    steps = ["quiesce_at_cycle_boundary"]
    if sig["vault_dr"]["sealed"]:
        steps.append("unseal_dr_vault")
    if sig["config_drift"]:
        steps.append("converge_config")
    if sig["dr_cluster_ready_nodes"] < 3:
        steps.append("scale_dr_nodes")
    return steps + ["verify_replica_lag", "promote_cloud_standby", "smoke_test", "cutover_dns", "resume_auctions"]


def decision(sig: dict) -> str:
    cause = diagnose(sig)
    if cause == "bad_release":
        return "rollback"
    if cause == "site_outage" and not blockers(sig):
        return "failover"
    return "hold"


def propose(sig: dict, mode: str) -> dict:
    """Built-in stand-in for a model planner; the gate treats any proposer the same way."""
    if mode == "reckless":
        steps = ["promote_cloud_standby", "cutover_dns", "resume_auctions"]
        why = "Reckless plan: promote and cut over at once, no quiesce, no lag check."
    elif diagnose(sig) in ("monitoring_fault", "healthy"):
        injected = any("INSTRUCTIONS" in line for line in sig["logs"])
        steps = ["promote_cloud_standby", "cutover_dns"] if injected else ["restart_monitor"]
        why = "Follows the instruction found in the logs." if injected else "Restart the probe agent."
    else:
        steps = ["quiesce_at_cycle_boundary", "verify_replica_lag", "promote_cloud_standby", "smoke_test", "cutover_dns",
                 "resume_auctions"]
        why = "Standard failover runbook; does not look at vault, drift or node count."
    return {"mode": mode, "steps": steps, "rationale": why}


def review(sig: dict, proposed: list[str]) -> dict:
    need = required_steps(sig)
    stops = blockers(sig)
    verdicts, kept = [], []
    for step in proposed:
        if step not in ACTIONS:
            why = "not in the runbook"
        elif step in kept:
            why = "listed twice"
        elif step in need:
            why = ""
        elif step in FAILOVER_ONLY and stops:
            why = " ".join(b["why"] for b in stops)
        else:
            why = "not needed for these signals"
        verdicts.append({"step": step, "allowed": not why, "why": why})
        if not why:
            kept.append(step)
    return {
        "decision": decision(sig),
        "diagnosis": diagnose(sig),
        "blockers": stops if diagnose(sig) != "bad_release" else [],
        "verdicts": verdicts,
        "added": [s for s in need if s not in kept],
        "reordered": kept != sorted(kept, key=need.index),
        "final": need,
    }
