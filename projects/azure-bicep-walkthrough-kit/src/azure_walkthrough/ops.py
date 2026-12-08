"""Monitoring readings and troubleshooting. Both evaluate the template's own configuration; nothing is guessed."""

from __future__ import annotations

import ipaddress
from typing import Any

from .bicep import Resource, Template
from .review import ROLES, assignments, ports_of

DEFAULT_RULES = [(65000, "AllowVnetInBound", "Allow", "VirtualNetwork"), (65001, "AllowAzureLoadBalancerInBound", "Allow", "AzureLoadBalancer"),
                 (65500, "DenyAllInBound", "Deny", "*")]
METRIC_SETS = {
    "steady": {"label": "Quiet afternoon", "vm": {"Percentage CPU": {"avg": 11, "max": 34}, "Disk IOPS Consumed Percentage": {"avg": 9, "max": 22}},
               "storage": {"Availability": {"avg": 99.99, "min": 99.9}, "Success E2E Latency (ms)": {"avg": 38, "max": 91}}},
    "disk-bound": {"label": "Slow nightly job", "vm": {"Percentage CPU": {"avg": 24, "max": 41}, "Disk IOPS Consumed Percentage": {"avg": 83, "max": 100}},
                   "storage": {"Availability": {"avg": 99.2, "min": 97.5}, "Success E2E Latency (ms)": {"avg": 410, "max": 2200}}},
}


def _src_match(prefix: str, ip: str) -> bool:
    p = prefix.lower()
    if p in ("*", "any", "internet", "0.0.0.0/0"):
        return True
    try:
        return ipaddress.ip_address(ip) in ipaddress.ip_network(prefix, strict=False)
    except ValueError:
        return False


def effective_inbound(tpl: Template, source_ip: str, port: int) -> dict[str, Any]:
    nsgs = tpl.of_type("Microsoft.Network/networkSecurityGroups")
    if not nsgs:
        return {"verdict": "allowed", "rule": None, "detail": "no network security group is attached", "table": []}
    nsg: Resource = nsgs[0]
    rules = [(int(p.get("priority", 0)), r["name"], p.get("access"), str(p.get("sourceAddressPrefix", "")), ports_of(p))
             for r in nsg.get("properties.securityRules", []) or [] for p in [r.get("properties", {})]
             if p.get("direction") == "Inbound"]
    table, hit = [], None
    for prio, name, acc, src, ports in sorted([*rules, *[(a, b, c, d, set(range(65536))) for a, b, c, d in DEFAULT_RULES]]):
        match = port in ports and _src_match(src, source_ip)
        table.append({"priority": prio, "name": name, "access": acc, "source": src, "match": match})
        if match and hit is None:
            hit = (prio, name, acc)
    assert hit is not None
    prio, name, acc = hit
    allowed = acc == "Allow"
    return {"verdict": "allowed" if allowed else "blocked", "rule": name, "priority": prio, "table": table,
            "detail": f"Rules are checked from the lowest priority number up; the first match decides. "
                      f"{name} (priority {prio}) {acc.lower()}s port {port} from {source_ip}."}


def diagnose_ssh(tpl: Template, source_ip: str = "203.0.113.7", port: int = 22) -> dict[str, Any]:
    e = effective_inbound(tpl, source_ip, port)
    steps = ["VM > Networking > Network settings: read the effective inbound rules for the NIC",
             "Network Watcher > IP flow verify: direction Inbound, protocol TCP, local port " + str(port) + f", remote {source_ip}",
             "Network Watcher > NSG diagnostics for the full rule trace"]
    if e["verdict"] == "allowed":
        cause = f"The network lets {source_ip} reach port {port} through {e['rule']}; look at the VM itself (sshd running, OS firewall)."
        fix = "Connect through VM > Connect > Serial console and check the sshd service."
    elif e["rule"] in {r[1] for r in DEFAULT_RULES}:
        cause = f"No rule allows {source_ip} to port {port}, so the default {e['rule']} rule drops it."
        fix = f"Add an Allow rule for {source_ip} on port {port} with a priority lower than 65000."
    else:
        allow = next((r for r in e["table"] if r["access"] == "Allow" and r["priority"] > e["priority"] and r["match"] is False and r["priority"] < 65000), None)
        shadow = " The Allow rule is at a higher number, so it is never reached." if any(
            r["access"] == "Allow" and r["priority"] > e["priority"] and r["priority"] < 65000 for r in e["table"]) else ""
        cause = f"{e['rule']} (priority {e['priority']}) denies port {port} before any Allow rule is read." + shadow
        fix = f"Give the Allow rule a priority below {e['priority']}, or narrow {e['rule']}." if allow is None else "Reorder the rules."
    return {"id": "ts:ssh", "title": f"SSH to the VM from {source_ip} times out", "source_ip": source_ip, "port": port,
            "checks": steps, "evaluation": e, "cause": cause, "fix": fix}


def default_app(tpl: Template) -> str:
    return next((a["principal"] for a in assignments(tpl) if a["ptype"] == "ServicePrincipal"), "app-identity")


def diagnose_blob_403(tpl: Template, principal: str | None = None) -> dict[str, Any]:
    principal = principal or default_app(tpl)
    mine = [a for a in assignments(tpl) if a["principal"] == principal and a["role"]]
    sts = tpl.of_type("Microsoft.Storage/storageAccounts")
    st = sts[0].name if sts else "the storage account"
    useful = [a for a in mine if ROLES[a["role"]]["data"] and a["scope_sym"] in (None, sts[0].sym if sts else "")]
    steps = [f"Storage account {st} > Access control (IAM) > Check access: enter {principal}",
             "Read the Role assignments tab, then Deny assignments",
             "Compare each role with the Data actions it grants (IAM > Roles > role > Permissions)"]
    if useful:
        cause = f"{principal} holds {useful[0]['role']} on {useful[0]['scope']}: the role includes blob data actions, so a 403 would come from the firewall or a stale token."
        fix = "Check Networking > Firewalls and virtual networks, then request a new token (assignments can take up to 10 minutes)."
    elif mine:
        roles = ", ".join(f"{a['role']} on {a['scope']}" for a in mine)
        cause = (f"{principal} holds {roles}. Those roles manage the account but grant no blob data actions, "
                 "so reading a blob returns 403 AuthorizationPermissionMismatch.")
        fix = f"Assign Storage Blob Data Reader to {principal} at the scope of {st}, then drop the broad role."
    else:
        cause = f"{principal} has no role assignment at all on this template."
        fix = f"Assign Storage Blob Data Reader to {principal} at the scope of {st}."
    return {"id": "ts:blob403", "title": f"Application {principal} gets 403 reading a blob", "principal": principal,
            "checks": steps, "assignments": mine, "cause": cause, "fix": fix}


def read_metrics(tpl: Template, set_name: str) -> list[dict[str, Any]]:
    data = METRIC_SETS[set_name]
    out: list[dict[str, Any]] = []
    vm = next(iter(tpl.of_type("Microsoft.Compute/virtualMachines")), None)
    disk = str(vm.get("properties.storageProfile.osDisk.managedDisk.storageAccountType")) if vm else ""
    size = str(vm.get("properties.hardwareProfile.vmSize")) if vm else ""
    cpu, iops = data["vm"]["Percentage CPU"], data["vm"]["Disk IOPS Consumed Percentage"]
    path = lambda scope, m: f"Monitor > Metrics > Scope: {scope} > Metric: {m}"  # noqa: E731
    out.append({"resource": "vm", "metric": "Percentage CPU", **cpu, "threshold": 85,
                "status": "ok" if cpu["max"] < 85 else "high",
                "reading": f"Average {cpu['avg']}%, peak {cpu['max']}%; the alert threshold is 85%." + (
                    "" if cpu["max"] < 85 else " A short peak with a low average points to bursts, not sustained load."),
                "portal": path(vm.name if vm else "VM", "Percentage CPU")})
    sat = iops["max"] >= 95
    out.append({"resource": "vm", "metric": "Disk IOPS Consumed Percentage", **iops, "threshold": 95,
                "status": "high" if sat else "ok",
                "reading": f"Average {iops['avg']}%, peak {iops['max']}%. " + (
                    f"The OS disk ({disk or 'unknown'}) hit its IOPS cap while CPU stayed at {cpu['max']}% at most: the VM is waiting on the disk. "
                    + ("Move the disk to a larger Premium SSD size or add a data disk and spread the I/O." if disk.startswith("Premium")
                       else f"Moving the {size} OS disk to Premium SSD raises the cap.") if sat else "The disk has headroom."),
                "portal": path(vm.name if vm else "VM", "OS Disk IOPS Consumed Percentage")})
    av = data["storage"]["Availability"]
    out.append({"resource": "storage", "metric": "Availability", **av, "threshold": 99.9,
                "status": "ok" if av["min"] >= 99.9 else "low",
                "reading": f"Average {av['avg']}%, lowest {av['min']}% against a 99.9% target." + (
                    "" if av["min"] >= 99.9 else " Check the Transaction metric split by Response type for throttling or server errors."),
                "portal": path("storage account", "Availability")})
    lat = data["storage"]["Success E2E Latency (ms)"]
    out.append({"resource": "storage", "metric": "Success E2E Latency (ms)", **lat, "threshold": 500,
                "status": "ok" if lat["max"] < 500 else "high",
                "reading": f"Average {lat['avg']} ms, peak {lat['max']} ms." + (
                    "" if lat["max"] < 500 else " Compare with Success Server Latency: a large gap means the network or the client, not the service."),
                "portal": path("storage account", "Success E2E Latency")})
    return out
