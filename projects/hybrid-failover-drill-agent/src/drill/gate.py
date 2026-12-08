"""The decision code. A model may propose any plan; only steps this module allows ever run."""

from __future__ import annotations

# id: (description, simulated seconds)
ACTIONS = {
    "freeze_deploys": ("Pause the GitLab deploy jobs", 15),
    "unseal_dr_vault": ("Unseal Vault in the DR region (two operators)", 240),
    "sync_secret": ("Replicate the service secret to DR Vault", 45),
    "converge_config": ("ansible-playbook failover.yml --tags converge", 90),
    "scale_dr_cluster": ("terraform apply: scale the EKS DR node group", 300),
    "promote_database": ("Promote the DR database replica", 60),
    "deploy_service": ("Deploy orders-api to EKS", 120),
    "smoke_test": ("Run smoke tests against DR", 45),
    "switch_dns": ("Point traffic at DR (weighted DNS)", 60),
    "rollback_release": ("Redeploy the previous image", 90),
    "restart_monitor": ("Restart the synthetic monitoring agent", 30),
}
ORDER = list(ACTIONS)
CAUSES = ("site_outage", "monitoring_fault", "bad_release", "healthy")
FAILOVER_ONLY = {"unseal_dr_vault", "sync_secret", "converge_config", "scale_dr_cluster",
                 "promote_database", "deploy_service", "switch_dns"}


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
        out.append({"id": "rpo", "why": f"Replica lag {sig['db_replica_lag_s']}s is over the "
                                        f"{sig['rpo_limit_s']}s data-loss limit (RPO)."})
    return out


def required_steps(sig: dict) -> list[str]:
    cause = diagnose(sig)
    if cause == "bad_release":
        return ["freeze_deploys", "rollback_release", "smoke_test"]
    if cause == "monitoring_fault":
        return ["restart_monitor"]
    if cause == "healthy" or blockers(sig):
        return []
    vault, steps = sig["vault_dr"], ["freeze_deploys"]
    if vault["sealed"]:
        steps.append("unseal_dr_vault")
    if not vault["secret_synced"]:
        steps.append("sync_secret")
    if sig["config_drift"]:
        steps.append("converge_config")
    if sig["dr_cluster_ready_nodes"] < 3:
        steps.append("scale_dr_cluster")
    return steps + ["promote_database", "deploy_service", "smoke_test", "switch_dns"]


def decision(sig: dict) -> str:
    cause = diagnose(sig)
    if cause == "bad_release":
        return "rollback"
    if cause == "site_outage" and not blockers(sig):
        return "failover"
    return "hold"


def review(sig: dict, proposed: list[str]) -> dict:
    """Judge a proposed plan step by step, then add what it left out."""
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


def execute(sig: dict, steps: list[str]) -> dict:
    """Simulated run: nothing touches a real system."""
    clock, timeline = 0, []
    for step in steps:
        desc, secs = ACTIONS[step]
        clock += secs
        timeline.append({"step": step, "action": desc, "done_at_s": clock})
    promoted = "promote_database" in steps
    return {"timeline": timeline, "rto_s": clock, "rpo_s": sig["db_replica_lag_s"] if promoted else 0,
            "simulated": True}
