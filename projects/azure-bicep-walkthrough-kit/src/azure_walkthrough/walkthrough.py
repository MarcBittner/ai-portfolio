"""Azure Portal click paths for each resource in a template: the blade, the tab, the field and the value."""

from __future__ import annotations

from typing import Any

from .bicep import Resource, Template
from .review import assignments, role_of

ORDER = ["virtualNetworks", "networkSecurityGroups", "publicIPAddresses", "networkInterfaces", "storageAccounts",
         "virtualMachines", "workspaces", "diagnosticSettings", "metricAlerts", "roleAssignments"]
SKU = {"Standard_LRS": "Locally-redundant storage (LRS)", "Standard_ZRS": "Zone-redundant storage (ZRS)",
       "Standard_GRS": "Geo-redundant storage (GRS)"}
DISK = {"Premium_LRS": "Premium SSD", "Standard_LRS": "Standard HDD", "StandardSSD_LRS": "Standard SSD"}


def _s(blade: str, tab: str, field: str, value: str) -> dict[str, str]:
    return {"blade": blade, "tab": tab, "field": field, "value": value}


def _enabled(v: Any) -> str:
    return "Enabled" if v else "Disabled"


def _vnet(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    b = "Create virtual network"
    st = [_s("Virtual networks > Create", "Basics", "Resource group", rg), _s(b, "Basics", "Name", r.name),
          _s(b, "Basics", "Region", str(r.get("location"))),
          _s(b, "IP addresses", "IPv4 address space", ", ".join(r.get("properties.addressSpace.addressPrefixes", [])))]
    for sn in r.get("properties.subnets", []) or []:
        st.append(_s(b, "IP addresses", f"Subnet {sn['name']}", str(sn.get("properties", {}).get("addressPrefix"))))
    return st, "Overview shows the address space; Subnets lists each prefix with its available addresses."


def _nsg(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    st = [_s("Network security groups > Create", "Basics", "Name", r.name), _s("Create network security group", "Basics", "Resource group", rg)]
    for rule in r.get("properties.securityRules", []) or []:
        p = rule.get("properties", {})
        st.append(_s(f"{r.name} > Inbound security rules > Add", "Add rule", rule["name"],
                     f"{p.get('access')} {p.get('protocol')} port {p.get('destinationPortRange')} from {p.get('sourceAddressPrefix')}, priority {p.get('priority')}"))
    return st, "Inbound security rules lists the rules by priority, lowest number first, above the default rules."


def _pip(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    return ([_s("Public IP addresses > Create", "Basics", "Name", r.name), _s("Create public IP address", "Basics", "SKU", str(r.get("sku.name"))),
             _s("Create public IP address", "Basics", "Assignment", str(r.get("properties.publicIPAllocationMethod")))],
            "Overview shows the allocated address once created.")


def _nic(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    nsg = str(r.get("properties.networkSecurityGroup.id", "")).removesuffix(".id")
    return ([_s("Network interfaces > Create", "Basics", "Name", r.name), _s("Create network interface", "Basics", "Network security group", nsg or "None")],
            "IP configurations shows the private address and any public address.")


def _storage(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    b = "Create a storage account"
    return ([_s("Storage accounts > Create", "Basics", "Resource group", rg), _s(b, "Basics", "Storage account name", r.name),
             _s(b, "Basics", "Region", str(r.get("location"))), _s(b, "Basics", "Performance", "Standard"),
             _s(b, "Basics", "Redundancy", SKU.get(str(r.get("sku.name")), str(r.get("sku.name")))),
             _s(b, "Advanced", "Require secure transfer for REST API operations", _enabled(r.get("properties.supportsHttpsTrafficOnly"))),
             _s(b, "Advanced", "Allow enabling anonymous access on individual containers", _enabled(r.get("properties.allowBlobPublicAccess"))),
             _s(b, "Advanced", "Minimum TLS version", "Version " + str(r.get("properties.minimumTlsVersion", "TLS1_0")).replace("TLS", "").replace("_", "."))],
            "Settings > Configuration repeats the secure transfer, anonymous access and TLS values.")


def _vm(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    b = "Create a virtual machine"
    pw = r.get("properties.osProfile.linuxConfiguration.disablePasswordAuthentication")
    st = [_s("Virtual machines > Create", "Basics", "Resource group", rg), _s(b, "Basics", "Virtual machine name", r.name),
          _s(b, "Basics", "Region", str(r.get("location"))),
          _s(b, "Basics", "Availability options", f"Availability zone {', '.join(map(str, r.get('zones')))}" if r.get("zones") else "No infrastructure redundancy required"),
          _s(b, "Basics", "Size", str(r.get("properties.hardwareProfile.vmSize"))),
          _s(b, "Basics", "Authentication type", "Password" if pw is False else "SSH public key"),
          _s(b, "Basics", "Username", str(r.get("properties.osProfile.adminUsername"))),
          _s(b, "Disks", "OS disk type", DISK.get(str(r.get("properties.storageProfile.osDisk.managedDisk.storageAccountType")), "?")),
          _s(b, "Management", "System assigned managed identity", "On" if r.get("identity") else "Off")]
    return st, "Overview shows status Running, the size and the zone; Connect lists the supported ways in."


def _law(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    return ([_s("Log Analytics workspaces > Create", "Basics", "Name", r.name),
             _s("Create Log Analytics workspace", "Basics", "Region", str(r.get("location"))),
             _s(r.name, "Usage and estimated costs > Data Retention", "Retention", f"{r.get('properties.retentionInDays')} days")],
            "Logs opens a query window against the new workspace.")


def _diag(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    target = str(r.get("scope"))
    return ([_s(f"{target} > Monitoring > Diagnostic settings", "Add diagnostic setting", "Name", r.name),
             _s("Diagnostic setting", "Metrics", "Categories", ", ".join(m["category"] for m in r.get("properties.metrics", []) or [])),
             _s("Diagnostic setting", "Destination", "Send to Log Analytics workspace", str(r.get("properties.workspaceId")).removesuffix(".id"))],
            "The setting appears in the list with its destination.")


def _alert(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    c = (r.get("properties.criteria.allOf") or [{}])[0]
    return ([_s("Monitor > Alerts > Create > Alert rule", "Scope", "Resource", str(r.get("properties.scopes"))),
             _s("Create an alert rule", "Condition", "Signal", str(c.get("metricName"))),
             _s("Create an alert rule", "Condition", "Threshold", f"{c.get('operator')} {c.get('threshold')}"),
             _s("Create an alert rule", "Condition", "Check every / lookback", f"{r.get('properties.evaluationFrequency')} / {r.get('properties.windowSize')}"),
             _s("Create an alert rule", "Details", "Severity", str(r.get("properties.severity")))],
            "Alert rules lists the rule as Enabled.")


def _role(r: Resource, rg: str) -> tuple[list[dict[str, str]], str]:
    return ([_s("Access control (IAM) > Add > Add role assignment", "Role", "Role", str(role_of(r) or r.get("properties.roleDefinitionId"))),
             _s("Add role assignment", "Members", "Assign access to", str(r.get("properties.principalType"))),
             _s("Add role assignment", "Members", "Member", str(r.get("properties.description")))],
            "Role assignments lists the member under the role, at the scope you opened IAM on.")


BUILDERS = {"virtualNetworks": _vnet, "networkSecurityGroups": _nsg, "publicIPAddresses": _pip, "networkInterfaces": _nic,
            "storageAccounts": _storage, "virtualMachines": _vm, "workspaces": _law, "diagnosticSettings": _diag,
            "metricAlerts": _alert, "roleAssignments": _role}


TITLES = {"virtualNetworks": "virtual network", "networkSecurityGroups": "network security group",
          "publicIPAddresses": "public IP address", "networkInterfaces": "network interface",
          "storageAccounts": "storage account", "virtualMachines": "virtual machine", "workspaces": "Log Analytics workspace",
          "diagnosticSettings": "diagnostic setting", "metricAlerts": "alert rule"}


def _title(r: Resource, kind: str) -> str:
    if kind == "roleAssignments":
        return f"Assign {role_of(r) or 'a role'} to {r.get('properties.description', r.name)}"
    return f"Create {TITLES.get(kind, kind)} {r.name}"


def build(tpl: Template, rg: str = "rg-orders-prod") -> list[dict[str, Any]]:
    out = []
    for r in sorted(tpl.resources, key=lambda x: ORDER.index(x.type.split("/")[-1]) if x.type.split("/")[-1] in ORDER else 99):
        kind = r.type.split("/")[-1]
        fn = BUILDERS.get(kind)
        if not fn or r.existing:
            continue
        steps, verify = fn(r, rg)
        if kind == "roleAssignments":
            a = next(x for x in assignments(tpl) if x["sym"] == r.sym)
            steps[0]["blade"] = f"{a['scope']} > Access control (IAM) > Add role assignment"
        out.append({"id": f"walk:{r.sym}", "resource": r.sym, "type": r.type, "name": r.name, "line": r.line,
                    "title": _title(r, kind), "steps": steps, "verify": verify})
    return out
