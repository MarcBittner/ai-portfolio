"""Drill evidence: measured recovery against targets, plus the ansible check-mode and terraform plan views for the standby."""

from __future__ import annotations

RTO_TARGET_S = 600
LOSS_TARGET_CYCLES = 1
STANDBY_NODES = 3


def ansible_check(sig: dict, converged: bool) -> str:
    drift = [] if converged else sig["config_drift"]
    lines = ["$ ansible-playbook -i inventory/dr.ini dr-converge.yml --check --diff", "",
             "PLAY [Converge the cloud standby] *****************************************"]
    joined = " ".join(drift)
    tasks = [
        ("Gathering Facts", False, ""),
        ("matching-engine.conf", "conf" in joined, "cutoff_grace_ms: 0 -> 15"),
        ("chrony sources", "chrony" in joined, "pool: drifted -> declared"),
        ("order-gateway unit", False, ""),
    ]
    for name, changed, diff in tasks:
        lines.append(f"TASK [{name}] " + "*" * max(3, 60 - len(name)))
        lines.append("changed: [standby-1]" if changed else "ok: [standby-1]")
        if changed and diff:
            lines.append(f"    --- before / +++ after: {diff}")
    changed_n = sum(1 for _, c, _ in tasks if c)
    lines += ["", "PLAY RECAP ****************************************************************",
              f"standby-1 : ok={len(tasks) - changed_n} changed={changed_n} unreachable=0 failed=0",
              "", "(rendered from the scenario's drift signal; ansible was not executed)"]
    return "\n".join(lines)


def terraform_plan(sig: dict, scaled: bool) -> str:
    ready = STANDBY_NODES if scaled else sig["dr_cluster_ready_nodes"]
    add = max(0, STANDBY_NODES - ready)
    head = ["$ terraform plan -var-file=standby.tfvars", ""]
    if not add:
        body = ["aws_eks_node_group.standby: Refreshing state... [id=standby-us-west-2]",
                "", "No changes. Your infrastructure matches the configuration."]
        summary = "Plan: 0 to add, 0 to change, 0 to destroy."
    else:
        body = [f"  # aws_instance.standby_node[{i}] will be created" for i in range(ready, STANDBY_NODES)]
        summary = f"Plan: {add} to add, 0 to change, 0 to destroy."
    return "\n".join(head + body + ["", summary, "", "(rendered from the scenario's node count; terraform was not executed)"])


def build(drill: dict, progress: dict | None, numbers: dict | None) -> dict:
    sig = drill["signals"]
    steps = set(drill["gate"]["final"])
    ran = set(progress["completed_steps"]) if progress else set()
    out = {
        "targets": {"rto_s": RTO_TARGET_S, "data_loss_cycles": LOSS_TARGET_CYCLES},
        "ansible_check": ansible_check(sig, "converge_config" in ran),
        "ansible_planned": "converge_config" in steps,
        "terraform_plan": terraform_plan(sig, "scale_dr_nodes" in ran),
        "measured": None,
    }
    if numbers:
        out["measured"] = {
            **numbers,
            "rto_pass": numbers["rto_s"] <= RTO_TARGET_S,
            "loss_pass": numbers["data_loss_cycles"] <= LOSS_TARGET_CYCLES,
        }
    return out
