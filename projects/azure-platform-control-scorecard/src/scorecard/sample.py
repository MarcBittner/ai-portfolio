"""An invented small-business lender's subscription. Days are counted back from today, so the sample never goes stale."""

REQUIRED_TAGS = ("owner", "environment", "data-class", "cost-center")
_SUB = "/subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups"

_TYPES = {
    "sql": "Microsoft.Sql/servers/databases",
    "app": "Microsoft.Web/sites",
    "kv": "Microsoft.KeyVault/vaults",
    "st": "Microsoft.Storage/storageAccounts",
    "vnet": "Microsoft.Network/virtualNetworks",
    "nsg": "Microsoft.Network/networkSecurityGroups",
    "law": "Microsoft.OperationalInsights/workspaces",
    "vm": "Microsoft.Compute/virtualMachines",
    "disk": "Microsoft.Compute/disks",
    "ip": "Microsoft.Network/publicIPAddresses",
}

# name, group, missing tags, managed by code
_ROWS = [
    ("sql-loans", "data", (), True), ("sql-underwriting", "data", (), True), ("st-statements", "data", (), True),
    ("st-exports", "data", ("data-class",), False), ("kv-platform", "core", (), True), ("vnet-hub", "core", (), True),
    ("nsg-app", "core", (), True), ("nsg-data", "core", (), True), ("law-central", "core", (), True),
    ("app-portal", "apps", (), True), ("app-broker-api", "apps", (), True), ("app-doc-intake", "apps", (), True),
    ("app-model-scoring", "apps", ("cost-center",), False), ("vm-jump", "ops", ("owner", "cost-center"), False),
    ("disk-old-jump", "ops", ("owner", "environment", "cost-center"), False), ("ip-unused", "ops", ("owner",), False),
    ("vm-report", "ops", (), True), ("disk-report", "ops", (), True), ("kv-apps", "apps", (), True), ("st-logs", "core", (), True),
]

MONTHLY_SAVINGS = {"disk-old-jump": (38, "Unattached disk"), "ip-unused": (4, "Public address attached to nothing"), "vm-jump": (112, "Jump box running all night; stop it outside work hours")}


def resources() -> list[dict]:
    out = []
    for name, group, missing, coded in _ROWS:
        values = {"owner": "platform", "environment": "prod", "data-class": "confidential" if group == "data" else "internal", "cost-center": "CC-100"}
        out.append({"id": f"{_SUB}/rg-{group}/providers/{_TYPES[name.split('-')[0]]}/{name}", "name": name, "type": _TYPES[name.split("-")[0]], "resourceGroup": f"rg-{group}",
                    "tags": {k: v for k, v in values.items() if k not in missing}, "_coded": coded})
    return out


def state_ids() -> list[str]:
    return [r["id"] for r in resources() if r["_coded"]]


def roles() -> list[dict]:
    sub = "/subscriptions/00000000-0000-0000-0000-000000000000"
    rows = [
        ("admin-jdoe@example.com", "User", "Owner", sub),
        ("admin-msp@example.com", "User", "Contributor", sub),
        ("sp-pipeline", "ServicePrincipal", "Owner", sub),
        ("analyst@example.com", "User", "Reader", sub),
        ("grp-platform-readers", "Group", "Reader", sub),
        ("app-portal-identity", "ServicePrincipal", "Key Vault Secrets User", sub + "/resourceGroups/rg-apps"),
    ]
    return [{"principalName": n, "principalType": t, "roleDefinitionName": r, "scope": s} for n, t, r, s in rows]


# title, severity, days open
FINDINGS = [
    ("Export storage account allows public blob access", "critical", 19, "st-exports", "az storage account update -n st-exports -g rg-data --allow-blob-public-access false"),
    ("Jump box accepts RDP from any address", "critical", 3, "nsg-app", "az network nsg rule update -g rg-core --nsg-name nsg-app -n rdp --source-address-prefixes <office-cidr>"),
    ("Report VM missing a security update", "high", 44, "vm-report", "az vm install-patches -g rg-ops -n vm-report --maximum-duration PT2H --reboot-setting IfRequired"
     " --classifications-to-include-linux Security"),
    ("Key vault has no purge protection", "medium", 61, "kv-apps", "az keyvault update -n kv-apps -g rg-apps --enable-purge-protection true"),
]

# system, days since the last restore test that was checked (None: never), minutes to restore, target minutes
DR_TESTS = [("Loan database", 71, 42, 60), ("Statements storage", 212, 25, 120), ("Portal (region failover)", 400, 95, 60), ("Underwriting database", None, None, 60)]

# service, minutes unavailable in the last 30 days
DOWNTIME = [("Customer portal", 18), ("Broker API", 71), ("Document intake", 6), ("Model scoring", 12)]
