"""Architecture and IAM review of a parsed template. Every finding cites the Bicep line it comes from."""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from .bicep import Resource, Template

ROLES: dict[str, dict[str, Any]] = {
    "Owner": {"guid": "8e3af657-a8ff-443c-a75c-2fe8c4bcb635", "privileged": True, "data": False,
              "summary": "all management actions, including granting access to others"},
    "Contributor": {"guid": "b24988ac-6180-42a0-ab88-20f7382dd24c", "privileged": True, "data": False,
                    "summary": "create and manage every resource, but cannot grant access and has no blob data access"},
    "User Access Administrator": {"guid": "18d7d88d-d35e-4fb5-a5c3-7773c20a72d9", "privileged": True, "data": False,
                                  "summary": "manage who has access to resources"},
    "Reader": {"guid": "acdd72a7-3385-48ef-bd42-f606fba81ae7", "privileged": False, "data": False,
               "summary": "view resources, change nothing"},
    "Monitoring Reader": {"guid": "43d0d8ad-25c7-4714-9337-8ba259a9fe05", "privileged": False, "data": False,
                          "summary": "read metrics and logs"},
    "Storage Blob Data Reader": {"guid": "2a2b9908-6ea1-4ae2-8e65-a410df84e7d1", "privileged": False, "data": True,
                                 "summary": "read blob data"},
    "Storage Blob Data Contributor": {"guid": "ba92f5b4-2d11-453d-a403-e96b0029c9fe", "privileged": False,
                                      "data": True, "summary": "read, write and delete blob data"},
    "Virtual Machine Contributor": {"guid": "9980e02c-c2be-4d73-94e8-173b1dc7cf3c", "privileged": False,
                                    "data": False, "summary": "manage virtual machines but not their network or storage"},
}
SEV = {"high": 0, "medium": 1, "low": 2}
RULES = {
    "nsg_open_mgmt": ("security", "high"), "storage_public_blob": ("security", "high"),
    "storage_https": ("security", "high"), "vm_password_auth": ("security", "high"),
    "iam_privileged_user": ("security", "high"), "iam_owner_rg": ("security", "high"),
    "storage_tls": ("security", "medium"), "vm_public_ip": ("security", "medium"),
    "iam_broad_app": ("security", "medium"), "storage_lrs_prod": ("reliability", "medium"),
    "vm_no_zone": ("reliability", "medium"), "no_alert": ("reliability", "medium"),
    "storage_no_diag": ("reliability", "low"), "vm_hdd_disk": ("performance", "medium"),
    "subnet_small": ("scalability", "medium"), "vm_no_identity": ("security", "low"),
}
MGMT_PORTS = {22, 3389}
ANY_SRC = {"*", "any", "internet", "0.0.0.0/0"}


def role_of(res: Resource) -> str | None:
    raw = str(res.get("properties.roleDefinitionId", ""))
    for name, r in ROLES.items():
        if name.lower() == raw.strip().lower() or r["guid"] in raw.lower():
            return name
    return None


def ports_of(rule: dict[str, Any]) -> set[int]:
    ranges = [rule.get("destinationPortRange"), *(rule.get("destinationPortRanges") or [])]
    out: set[int] = set()
    for rg in ranges:
        if rg is None:
            continue
        rg = str(rg)
        if rg == "*":
            return set(range(0, 65536))
        lo, _, hi = rg.partition("-")
        if lo.isdigit():
            out |= set(range(int(lo), int(hi or lo) + 1))
    return out


def subnet_usable(prefix: str) -> int:
    return max(ipaddress.ip_network(prefix, strict=False).num_addresses - 5, 0)


def assignments(tpl: Template) -> list[dict[str, Any]]:
    out = []
    for r in tpl.of_type("Microsoft.Authorization/roleAssignments"):
        scope = r.get("scope")
        target = tpl.by_sym(str(scope)) if scope is not None else None
        out.append({
            "sym": r.sym, "line": r.line, "role": role_of(r), "principal": r.get("properties.description", r.name),
            "principal_id": r.get("properties.principalId"), "ptype": r.get("properties.principalType", "User"),
            "scope": "resource group" if target is None else f"{target.type.split('/')[-1]} {target.name}",
            "scope_sym": None if target is None else target.sym,
        })
    return out


def _f(rule: str, res: Resource, path: str, title: str, why: str, fix: str, portal: list[str]) -> dict[str, Any]:
    pillar, sev = RULES[rule]
    return {"id": f"{rule}:{res.sym}", "rule": rule, "pillar": pillar, "severity": sev, "resource": res.sym,
            "line": res.line_of(path) if path else res.line, "title": title, "why": why, "fix": fix, "portal": portal}


def review(tpl: Template) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    env = None
    for r in tpl.resources:
        env = env or r.get("tags.env")

    for nsg in tpl.of_type("Microsoft.Network/networkSecurityGroups"):
        for rule in nsg.get("properties.securityRules", []) or []:
            p = rule.get("properties", {})
            src = str(p.get("sourceAddressPrefix", "")).lower()
            hit = ports_of(p) & MGMT_PORTS
            if p.get("access") == "Allow" and p.get("direction") == "Inbound" and src in ANY_SRC and hit:
                port = ", ".join(str(x) for x in sorted(hit))
                out.append(_f("nsg_open_mgmt", nsg, "",
                              f"Rule {rule['name']} exposes management port {port} to the internet",
                              f"Priority {p.get('priority')} allows inbound port {port} from {p.get('sourceAddressPrefix')}; "
                              "any host can attempt to sign in.",
                              f"sourceAddressPrefix: '203.0.113.0/24' // your office or a Bastion subnet, not {p.get('sourceAddressPrefix')}",
                              ["Network security groups", nsg.name, "Inbound security rules", rule["name"],
                               "Source: IP Addresses, enter the office range"]))
                out[-1]["line"] = rule["_lines"]["name"]
    for st in tpl.of_type("Microsoft.Storage/storageAccounts"):
        if st.get("properties.allowBlobPublicAccess") is True:
            out.append(_f("storage_public_blob", st, "properties.allowBlobPublicAccess",
                          f"{st.name} allows anonymous blob access",
                          "Any container set to public is readable by anyone with the URL.",
                          "allowBlobPublicAccess: false",
                          ["Storage accounts", st.name, "Settings > Configuration",
                           "Allow Blob anonymous access: Disabled"]))
        if st.get("properties.supportsHttpsTrafficOnly") is False:
            out.append(_f("storage_https", st, "properties.supportsHttpsTrafficOnly", f"{st.name} accepts plain HTTP",
                          "Secure transfer is off, so requests can travel unencrypted.",
                          "supportsHttpsTrafficOnly: true",
                          ["Storage accounts", st.name, "Settings > Configuration", "Secure transfer required: Enabled"]))
        tls = str(st.get("properties.minimumTlsVersion", "TLS1_0"))
        if tls in ("TLS1_0", "TLS1_1"):
            ver = tls.replace("TLS", "").replace("_", ".")
            out.append(_f("storage_tls", st, "properties.minimumTlsVersion", f"{st.name} still allows TLS {ver}",
                          f"The minimum TLS version is {ver}; 1.2 is the supported floor.",
                          "minimumTlsVersion: 'TLS1_2'",
                          ["Storage accounts", st.name, "Settings > Configuration", "Minimum TLS version: Version 1.2"]))
        sku = str(st.get("sku.name", ""))
        if sku.endswith("_LRS") and str(st.get("tags.env", env)) == "prod":
            out.append(_f("storage_lrs_prod", st, "sku.name", f"{st.name} is production data on {sku}",
                          "Locally redundant storage keeps 3 copies in one datacenter; a zone or datacenter loss takes the data offline.",
                          "sku: { name: 'Standard_ZRS' }",
                          ["Storage accounts", st.name, "Data management > Redundancy", "Change to ZRS"]))
        diag = [d for d in tpl.of_type("Microsoft.Insights/diagnosticSettings") if str(d.get("scope")) == st.sym]
        if not diag:
            out.append(_f("storage_no_diag", st, "", f"{st.name} sends no metrics or logs anywhere",
                          "Without a diagnostic setting, throttling and error trends cannot be queried after the fact.",
                          "resource diag 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = { scope: st ... }",
                          ["Storage accounts", st.name, "Monitoring > Diagnostic settings", "Add diagnostic setting",
                           "Send to Log Analytics workspace"]))
    for vm in tpl.of_type("Microsoft.Compute/virtualMachines"):
        if vm.get("properties.osProfile.linuxConfiguration.disablePasswordAuthentication") is False:
            out.append(_f("vm_password_auth", vm, "properties.osProfile.linuxConfiguration.disablePasswordAuthentication",
                          f"{vm.name} allows password sign-in", "Passwords can be guessed; SSH keys cannot.",
                          "disablePasswordAuthentication: true",
                          ["Virtual machines", vm.name, "Create > Administrator account", "Authentication type: SSH public key"]))
        if not vm.get("zones"):
            out.append(_f("vm_no_zone", vm, "", f"{vm.name} is pinned to no availability zone",
                          "A single instance with no zone loses its SLA tier and cannot survive a zone outage.",
                          "zones: ['1']",
                          ["Virtual machines", vm.name, "Create > Basics", "Availability options: Availability zone"]))
        if not vm.get("identity"):
            out.append(_f("vm_no_identity", vm, "", f"{vm.name} has no managed identity",
                          "Apps on the VM would need stored secrets to reach other Azure services.",
                          "identity: { type: 'SystemAssigned' }",
                          ["Virtual machines", vm.name, "Security > Identity", "System assigned: On"]))
        disk = str(vm.get("properties.storageProfile.osDisk.managedDisk.storageAccountType", ""))
        if disk == "Standard_LRS" and str(vm.get("tags.env", env)) == "prod":
            out.append(_f("vm_hdd_disk", vm, "properties.storageProfile.osDisk.managedDisk.storageAccountType",
                          f"{vm.name} runs production on a Standard HDD disk",
                          "Standard HDD gives up to 500 IOPS; Premium SSD P10 gives 500 IOPS baseline and bursts to 3,500.",
                          "storageAccountType: 'Premium_LRS'",
                          ["Virtual machines", vm.name, "Settings > Disks", "OS disk > Disk SKU: Premium SSD"]))
        nic_syms = [str(n.get("id", "")).removesuffix(".id") for n in vm.get("properties.networkProfile.networkInterfaces", [])
                    if isinstance(n, dict)]
        for nic in (tpl.by_sym(s) for s in nic_syms):
            if nic is None:
                continue
            for cfg in nic.get("properties.ipConfigurations", []) or []:
                if "publicIPAddress" in cfg.get("properties", {}):
                    out.append(_f("vm_public_ip", vm, "", f"{vm.name} has a public IP address",
                                  "Direct internet reachability widens the attack surface; Bastion or a load balancer avoids it.",
                                  "// remove publicIPAddress from the NIC; connect through Azure Bastion",
                                  ["Virtual machines", vm.name, "Networking", "Network interface > IP configurations",
                                   "Public IP address: Disassociate"]))
        alerts = [a for a in tpl.of_type("Microsoft.Insights/metricAlerts") if vm.sym in str(a.get("properties.scopes"))]
        if not alerts:
            out.append(_f("no_alert", vm, "", f"No alert watches {vm.name}",
                          "Nobody is told when CPU or availability degrades.",
                          "resource cpuAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = { scopes: [vm.id] ... }",
                          ["Monitor", "Alerts", "Create > Alert rule", f"Scope: {vm.name}", "Condition: Percentage CPU > 85"]))
    for vn in tpl.of_type("Microsoft.Network/virtualNetworks"):
        for sn in vn.get("properties.subnets", []) or []:
            pre = str(sn.get("properties", {}).get("addressPrefix", ""))
            try:
                usable = subnet_usable(pre)
            except ValueError:
                continue
            if usable < 27:
                total = usable + 5
                out.append(_f("subnet_small", vn, "properties.subnets",
                              f"Subnet {sn['name']} ({pre}) has only {usable} usable addresses",
                              f"{pre} holds {total} addresses and Azure reserves 5, leaving {usable}; scaling out stalls there.",
                              "addressPrefix: '10.10.1.0/24' // 251 usable",
                              ["Virtual networks", vn.name, "Settings > Subnets", sn["name"], "Subnet address range: /24"]))
    for a in assignments(tpl):
        role = a["role"]
        res = tpl.by_sym(a["sym"])
        if role is None or res is None or not ROLES[role]["privileged"]:
            continue
        if a["ptype"] == "User":
            out.append(_f("iam_privileged_user", res, "properties.principalType",
                          f"{a['principal']} holds {role} directly",
                          f"{role} ({ROLES[role]['summary']}) is assigned to an individual user at {a['scope']} scope; "
                          "access should go through a group so it can be reviewed and removed in one place.",
                          "principalType: 'Group' // assign to a security group",
                          ["Resource groups", "Access control (IAM)", "Role assignments", a["principal"],
                           "Remove, then Add role assignment to a group"]))
        elif role in ("Owner", "User Access Administrator") and a["scope_sym"] is None:
            out.append(_f("iam_owner_rg", res, "properties.roleDefinitionId", f"{a['principal']} holds {role} on the resource group",
                          f"{role} can grant access to anyone; reserve it for break-glass accounts or use Contributor.",
                          "roleDefinitionId: 'Contributor'",
                          ["Resource groups", "Access control (IAM)", "Role assignments", a["principal"], "Change role to Contributor"]))
        elif a["ptype"] == "ServicePrincipal" and a["scope_sym"] is None:
            out.append(_f("iam_broad_app", res, "properties.roleDefinitionId",
                          f"Workload identity {a['principal']} holds {role} on the whole resource group",
                          f"An application identity can change every resource in the group; "
                          f"{role} also gives no blob data access, so it is broad without being useful for reads.",
                          "// Storage Blob Data Reader scoped to the storage account instead",
                          ["Storage accounts", "Access control (IAM)", "Add role assignment", "Storage Blob Data Reader",
                           "Members: the application identity"]))
    out.sort(key=lambda f: (SEV[f["severity"]], f["line"]))
    return out


def summary(tpl: Template, findings: list[dict[str, Any]]) -> dict[str, Any]:
    pillars: dict[str, int] = {p: 0 for p in ("security", "reliability", "performance", "scalability")}
    for f in findings:
        pillars[f["pillar"]] += 1
    return {"resources": len(tpl.resources), "findings": len(findings), "pillars": pillars,
            "high": sum(f["severity"] == "high" for f in findings),
            "types": sorted({re.sub(r".*/", "", r.type) for r in tpl.resources})}
