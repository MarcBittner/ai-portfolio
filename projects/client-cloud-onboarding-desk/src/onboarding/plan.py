"""Cutover waves, target recommendations and the files an engineer takes away."""
from onboarding.rules import WORKSTREAMS

WAVE_STEPS = {
    "Identity": "Clean the directory, turn on directory sync, enforce multi-factor sign-in.",
    "Network": "Build the cloud networks and the office VPN, test routing and DNS.",
    "Servers": "Move or replace servers, with the old ones kept for rollback.",
    "Mail": "Apply retention, move mailboxes, then change MX and SPF.",
    "Files": "Copy shares to SharePoint, compare file counts, set old shares read-only.",
}
TARGETS = {
    "domain controller": ("Replace in Azure", "Keeps Active Directory sign-in for servers; synced to Entra ID."),
    "mail server": ("Retire", "Exchange Online takes over; remove after the last mailbox moves."),
    "file server": ("Retire", "Shares move to SharePoint."),
    "order management database": ("Move to Azure VM", "Vendor application: move unchanged, change later."),
    "risk batch": ("Move to AWS", "Linux batch job that can run on a schedule and stop when done."),
}


def waves(findings: list[dict]) -> list[dict]:
    out, held = [], False
    for number, stream in enumerate(WORKSTREAMS, 1):
        blockers = [f["title"] for f in findings if f["workstream"] == stream and f["blocker"]]
        status = "Blocked" if blockers else "Waiting" if held else "Ready"
        held = held or bool(blockers)
        out.append({"wave": number, "name": stream, "step": WAVE_STEPS[stream], "status": status,
                    "blockers": len(blockers)})
    return out


def recommendations(d: dict) -> list[dict]:
    return [{"server": s["name"], "role": s["role"], "os": s["os"],
             "target": TARGETS.get(s["role"], ("Needs review", ""))[0],
             "reason": TARGETS.get(s["role"], ("", "No standard pattern for this role; decide with the client."))[1]}
            for s in d["servers"]]


def powershell(findings: list[dict]) -> str:
    lines = ["# Remediation commands for review. Each one has -WhatIf: it reports and changes nothing.",
             "# Needs the ActiveDirectory, ExchangeOnlineManagement and SmbShare modules."]
    for f in findings:
        if f["script"]:
            lines += ["", "# " + " ".join(f["title"].split()), f["script"]]
    return "\n".join(lines) + "\n"


def terraform(d: dict) -> str:
    net = d["network"]
    return f'''# Networks for review. Office range {net["office"]} is reached over the VPN.
resource "azurerm_resource_group" "hub" {{
  name     = "rg-hub"
  location = "eastus2"
}}

resource "azurerm_virtual_network" "hub" {{
  name                = "vnet-hub"
  resource_group_name = azurerm_resource_group.hub.name
  location            = azurerm_resource_group.hub.location
  address_space       = ["{net["azure_vnet"]}"]
}}

resource "azurerm_subnet" "gateway" {{
  name                 = "GatewaySubnet"
  resource_group_name  = azurerm_resource_group.hub.name
  virtual_network_name = azurerm_virtual_network.hub.name
  address_prefixes     = [cidrsubnet("{net["azure_vnet"]}", 8, 255)]
}}

resource "aws_vpc" "batch" {{
  cidr_block           = "{net["aws_vpc"]}"
  enable_dns_hostnames = true
}}
'''


def record(d: dict, findings: list[dict]) -> str:
    def cell(value) -> str:
        return " ".join(str(value).split()).replace("|", "/")

    net = d["network"]
    out = [f"# Client environment record: {cell(d['client'])}", "",
           f"- Mail domain: {d['mail']['domain']}", f"- Accounts: {len(d['users'])}",
           f"- Office: {net['office']} · Azure: {net['azure_vnet']} · AWS: {net['aws_vpc']}", "",
           "## Servers", "", "| Server | Role | OS | Target |", "|---|---|---|---|"]
    out += [f"| {cell(r['server'])} | {cell(r['role'])} | {cell(r['os'])} | {r['target']} |" for r in recommendations(d)]
    out += ["", "## Cutover waves", ""]
    out += [f"{w['wave']}. {w['name']}: {w['status']}. {w['step']}" for w in waves(findings)]
    out += ["", "## Open items", ""]
    out += [f"- {'BLOCKER' if f['blocker'] else 'Note'}: {cell(f['title'])}. {f['action']}" for f in findings] or ["- None"]
    return "\n".join(out) + "\n"
