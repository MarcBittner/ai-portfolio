"""Fictional Bicep estates. render() is the only writer, so a sample and an eval template differ only in options."""

from __future__ import annotations

from dataclasses import dataclass, fields

SUB = "00000000-0000-4000-8000-"
ALICE, OPS, APP = SUB + "00000000a11c", SUB + "0000000000b5", SUB + "000000000a99"


@dataclass
class Opts:
    env: str = "prod"
    nsg: str = "restricted"
    public_blob: bool = False
    tls: str = "TLS1_2"
    https_only: bool = True
    sku: str = "Standard_ZRS"
    password_auth: bool = False
    public_ip: bool = False
    zone: bool = True
    identity: bool = True
    diag: bool = True
    alert: bool = True
    disk: str = "Premium_LRS"
    subnet: str = "10.10.1.0/24"
    iam: str = "good"

    @classmethod
    def from_dict(cls, d: dict) -> Opts:
        return cls(**{f.name: d[f.name] for f in fields(cls) if f.name in d})


NSG_RULES = {
    "restricted": [("allow-ssh-corp", 100, "22", "10.0.0.0/8", "Allow"), ("allow-https", 110, "443", "Internet", "Allow")],
    "open_mgmt": [("allow-ssh-any", 100, "22", "*", "Allow"), ("allow-rdp-any", 110, "3389", "*", "Allow")],
    "web_open": [("allow-https-any", 100, "443", "*", "Allow"), ("allow-ssh-corp", 110, "22", "10.0.0.0/8", "Allow")],
    "shadowed": [("deny-mgmt", 200, "22", "*", "Deny"), ("allow-ssh-partner", 300, "22", "203.0.113.0/24", "Allow")],
}
IAM = {
    "good": [("platform-ops", OPS, "Group", "Contributor", None), ("app-reader", APP, "ServicePrincipal", "Storage Blob Data Reader", "st")],
    "user_contributor": [("alice", ALICE, "User", "Contributor", None), ("app-reader", APP, "ServicePrincipal", "Storage Blob Data Reader", "st")],
    "owner_group": [("platform-ops", OPS, "Group", "Owner", None), ("app-reader", APP, "ServicePrincipal", "Storage Blob Data Reader", "st")],
    "app_ctrl_only": [("platform-ops", OPS, "Group", "Reader", None), ("app-identity", APP, "ServicePrincipal", "Contributor", None)],
}


def _prop(k: str, v: object, pad: str) -> str:
    return f"{pad}{k}: {'true' if v is True else 'false' if v is False else repr(v) if isinstance(v, str) else v}"


def render(o: Opts) -> str:
    out = [
        "targetScope = 'resourceGroup'",
        "param location string = 'eastus2'",
        f"var tags = {{ env: '{o.env}', app: 'orders' }}",
        "",
        "resource vnet 'Microsoft.Network/virtualNetworks@2023-09-01' = {",
        "  name: 'vnet-orders'", "  location: location", "  tags: tags",
        "  properties: {", "    addressSpace: { addressPrefixes: ['10.10.0.0/16'] }",
        "    subnets: [", "      {", "        name: 'web'", f"        properties: {{ addressPrefix: '{o.subnet}' }}",
        "      }", "    ]", "  }", "}", "",
        "resource nsg 'Microsoft.Network/networkSecurityGroups@2023-09-01' = {",
        "  name: 'nsg-web'", "  location: location", "  properties: {", "    securityRules: [",
    ]
    for name, prio, port, src, acc in NSG_RULES[o.nsg]:
        out += ["      {", f"        name: '{name}'", "        properties: {", f"          priority: {prio}",
                f"          access: '{acc}'", "          direction: 'Inbound'", "          protocol: 'Tcp'",
                f"          sourceAddressPrefix: '{src}'", "          sourcePortRange: '*'",
                "          destinationAddressPrefix: '*'", f"          destinationPortRange: '{port}'",
                "        }", "      }"]
    out += ["    ]", "  }", "}", ""]
    if o.public_ip:
        out += ["resource pip 'Microsoft.Network/publicIPAddresses@2023-09-01' = {", "  name: 'pip-web'",
                "  location: location", "  sku: { name: 'Standard' }",
                "  properties: { publicIPAllocationMethod: 'Static' }", "}", ""]
    out += ["resource nic 'Microsoft.Network/networkInterfaces@2023-09-01' = {", "  name: 'nic-web'",
            "  location: location", "  properties: {", "    networkSecurityGroup: { id: nsg.id }",
            "    ipConfigurations: [", "      {", "        name: 'ipconfig1'", "        properties: {",
            "          subnet: { id: vnet.properties.subnets[0].id }"]
    if o.public_ip:
        out.append("          publicIPAddress: { id: pip.id }")
    out += ["        }", "      }", "    ]", "  }", "}", "",
            "resource st 'Microsoft.Storage/storageAccounts@2023-01-01' = {", "  name: 'storders001'",
            "  location: location", "  tags: tags", "  kind: 'StorageV2'", f"  sku: {{ name: '{o.sku}' }}",
            "  properties: {", _prop("allowBlobPublicAccess", o.public_blob, "    "),
            _prop("supportsHttpsTrafficOnly", o.https_only, "    "), _prop("minimumTlsVersion", o.tls, "    "),
            "  }", "}", "",
            "resource vm 'Microsoft.Compute/virtualMachines@2023-09-01' = {", "  name: 'vm-web-01'",
            "  location: location", "  tags: tags"]
    if o.zone:
        out.append("  zones: ['1']")
    if o.identity:
        out.append("  identity: { type: 'SystemAssigned' }")
    out += ["  properties: {", "    hardwareProfile: { vmSize: 'Standard_D2s_v5' }", "    osProfile: {",
            "      computerName: 'web01'", "      adminUsername: 'azureuser'", "      linuxConfiguration: {",
            _prop("disablePasswordAuthentication", not o.password_auth, "        "), "      }", "    }",
            "    storageProfile: {", "      osDisk: {", "        createOption: 'FromImage'",
            f"        managedDisk: {{ storageAccountType: '{o.disk}' }}", "      }", "    }",
            "    networkProfile: { networkInterfaces: [{ id: nic.id }] }", "  }", "}", "",
            "resource law 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {", "  name: 'law-orders'",
            "  location: location", "  properties: { retentionInDays: 30 }", "}", ""]
    if o.diag:
        out += ["resource stDiag 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {",
                "  name: 'to-law'", "  scope: st", "  properties: {", "    workspaceId: law.id",
                "    metrics: [{ category: 'Transaction', enabled: true }]", "  }", "}", ""]
    if o.alert:
        out += ["resource cpuAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {", "  name: 'cpu-high'",
                "  location: 'global'", "  properties: {", "    severity: 2", "    scopes: [vm.id]",
                "    evaluationFrequency: 'PT5M'", "    windowSize: 'PT15M'", "    criteria: {",
                "      allOf: [{ metricName: 'Percentage CPU', operator: 'GreaterThan', threshold: 85 }]",
                "    }", "  }", "}", ""]
    for name, pid, ptype, role, scope in IAM[o.iam]:
        out += [f"resource ra{name.replace('-', '')} 'Microsoft.Authorization/roleAssignments@2022-04-01' = {{",
                f"  name: guid('{name}')"]
        if scope:
            out.append(f"  scope: {scope}")
        out += ["  properties: {", f"    roleDefinitionId: '{role}'", f"    principalId: '{pid}'",
                f"    principalType: '{ptype}'", f"    description: '{name}'", "  }", "}", ""]
    return "\n".join(out)


STARTER = Opts(nsg="open_mgmt", public_blob=True, tls="TLS1_0", sku="Standard_LRS", password_auth=True,
               public_ip=True, zone=False, identity=False, diag=False, alert=False, disk="Standard_LRS",
               subnet="10.10.1.0/29", iam="user_contributor")
SAMPLES = {
    "starter": {"label": "Starter web tier (many problems)", "opts": STARTER},
    "hardened": {"label": "Hardened web tier", "opts": Opts()},
    "broken-access": {"label": "Web tier that users cannot reach", "opts": Opts(nsg="shadowed", iam="app_ctrl_only")},
}


def sample_text(name: str) -> str:
    return render(SAMPLES[name]["opts"])
