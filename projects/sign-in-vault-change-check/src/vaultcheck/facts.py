"""Turns the Terraform plan, the Bicep result, the pipeline file and the live answer into one set of facts.

Anything neither a file nor a documented default decides is UNKNOWN, which never counts as fine.
"""

import ipaddress
import re
from dataclasses import dataclass, field

UNKNOWN = "unknown"
ZONE_NAME = "privatelink.vaultcore.azure.net"

# Built-in role ids, as the provider and Bicep write them.
ROLE_BY_ID = {
    "8e3af657-a8ff-443c-a75c-2fe8c4bcb635": "Owner",
    "b24988ac-6180-42a0-ab88-20f7382dd24c": "Contributor",
    "acdd72a7-3385-48ef-bd42-f606fba81ae7": "Reader",
    "18d7d88d-d35e-4fb5-a5c3-7773c20a72d9": "User Access Administrator",
    "f58310d9-a9f6-439a-9e8d-f62e7b41a168": "Role Based Access Control Administrator",
    "00482a5a-887f-4fb3-b363-3b7fe8e74483": "Key Vault Administrator",
    "4633458b-17de-408a-b874-0445c86b69e6": "Key Vault Secrets User",
    "b86a8fe4-44ce-4948-aee5-eccb2c155cd7": "Key Vault Secrets Officer",
    "12338af0-0e69-4776-bea7-57ae8d297424": "Key Vault Crypto User",
    "14b46e9e-c2b7-41b4-b07b-48a6ebf60603": "Key Vault Crypto Officer",
    "a4417e6f-fecd-4de8-b567-7b0420556985": "Key Vault Certificates Officer",
    "21090545-7ca7-4776-b22c-e363652d74d2": "Key Vault Reader",
    "b12aa53e-6015-4669-85d0-8515ebb3ae7f": "Private DNS Zone Contributor",
}
ID_BY_ROLE = {name: guid for guid, name in ROLE_BY_ID.items()}
ROLE_GIVERS = ("Owner", "User Access Administrator", "Role Based Access Control Administrator")
_ASSIGNMENTS = "/providers/microsoft.authorization/roleassignments/"


def same(a, b):
    return isinstance(a, str) and isinstance(b, str) and a.lower() == b.lower()


def covers(scope, resource_id):
    """True, False or UNKNOWN: is the resource at this scope or below it?"""
    if scope is None or "/providers/microsoft.management/" in scope.lower():
        return UNKNOWN
    return (resource_id.lower() + "/").startswith(scope.lower().rstrip("/") + "/")


def network_of(subnet_id):
    return subnet_id.lower().split("/subnets/")[0]


@dataclass
class Vault:
    public: str = "Enabled"  # Enabled, Disabled or UNKNOWN
    public_written: bool = False
    default_action: str = "Allow"  # Allow, Deny or UNKNOWN
    ip_rules: tuple = ()
    subnet_rules: tuple = ()
    bypass: str = "AzureServices"
    rbac: object = True  # True, False or UNKNOWN
    sku: str = ""


@dataclass
class Assignment:
    principal: str | None
    role: str | None
    scope: str | None
    condition: str | None
    source: tuple  # ("tf", name) or ("bicep", role id)


@dataclass
class Facts:
    broken: str = ""
    vault: Vault = field(default_factory=Vault)
    assignments: list = field(default_factory=list)
    planned: list = field(default_factory=list)  # the role assignments the release itself has to make
    endpoints: list = field(default_factory=list)
    links: list = field(default_factory=list)  # (zone id, network id), lower case
    peerings: set = field(default_factory=set)  # (from, to), lower case
    pools: dict = field(default_factory=dict)  # agent pool name -> subnet id
    services: dict = field(default_factory=dict)
    pipeline: tuple = (UNKNOWN, None)  # ("hosted"|"pool"|UNKNOWN, subnet id)


def _live(bundle, azure_id):
    for item in (bundle["live"] or {}).get("value", []):
        if same(item.get("id"), azure_id):
            return item.get("properties", {})
    return None


def _vault_from_plan(after, unknown):
    public = after.get("public_network_access_enabled")
    vault = Vault(sku=after.get("sku_name") or "")
    if unknown.get("public_network_access_enabled"):
        vault.public = UNKNOWN
    else:
        # null is the provider's documented default, true. It is never "off".
        vault.public = "Disabled" if public is False else "Enabled"
        vault.public_written = public is not None
    acl_unknown = unknown.get("network_acls")
    if acl_unknown is True or (isinstance(acl_unknown, list) and any(x is True or x for x in acl_unknown)):
        vault.default_action = UNKNOWN
    elif after.get("network_acls"):
        acl = after["network_acls"][0]
        vault.default_action = acl.get("default_action") or UNKNOWN
        vault.ip_rules = tuple(acl.get("ip_rules") or ())
        vault.subnet_rules = tuple(s.lower() for s in acl.get("virtual_network_subnet_ids") or ())
        vault.bypass = acl.get("bypass") or "AzureServices"
    rbac = after.get("rbac_authorization_enabled")
    vault.rbac = rbac if isinstance(rbac, bool) else UNKNOWN
    return vault


def _vault_from_live(properties):
    acl = properties.get("networkAcls") or {}
    return Vault(
        public=properties.get("publicNetworkAccess") or "Enabled",
        public_written=True,
        default_action=acl.get("defaultAction") or "Allow",
        ip_rules=tuple(r["value"] if isinstance(r, dict) else r for r in acl.get("ipRules") or ()),
        subnet_rules=tuple(r["id"].lower() for r in acl.get("virtualNetworkRules") or ()),
        bypass=acl.get("bypass") or "AzureServices",
        rbac=bool(properties.get("enableRbacAuthorization", False)),
        sku=(properties.get("sku") or {}).get("name", ""),
    )


def anyone(ip_rules):
    for rule in ip_rules:
        try:
            if ipaddress.ip_network(rule, strict=False).prefixlen < 8:
                return True
        except ValueError:
            continue
    return False


def _pool(yml):
    """The pipeline's top-level pool: Microsoft's own machines or a named pool."""
    block = re.search(r"^pool:[ \t]*\n((?:[ \t]+\S.*\n?)+)", yml, re.MULTILINE)
    if block:
        if re.search(r"^\s+vmImage:", block.group(1), re.MULTILINE):
            return "hosted", None
        name = re.search(r"^\s+name:\s*['\"]?([\w.-]+)", block.group(1), re.MULTILINE)
        if name:
            return "pool", name.group(1)
    return UNKNOWN, None


def read(bundle, *, live_vault=False, live_places=False):
    """Facts of the code; the two flags lay the live answer over the vault or over where services run."""
    facts = Facts()
    tf, bicep, register = bundle["tf"], bundle["bicep"], bundle["services"]
    changes = tf.get("resource_changes") if isinstance(tf, dict) else None
    predicted = bicep.get("predictedResources") if isinstance(bicep, dict) else None
    if not changes:
        facts.broken = "The Terraform plan is empty or cannot be read."
        return facts
    if not predicted:
        facts.broken = "The Bicep result is empty or cannot be read."
        return facts
    vault_id = register["vault"]

    live = [c for c in changes if c["change"]["actions"] != ["delete"]]
    by_type = {}
    for change in live:
        entry = (change["name"], change["change"]["after"] or {}, change["change"].get("after_unknown") or {})
        by_type.setdefault(change["type"], []).append(entry)

    vaults = [v for v in by_type.get("azurerm_key_vault", []) if same(v[1].get("id"), vault_id)]
    if not vaults:
        facts.broken = "The plan does not hold the vault, or only deletes it."
        return facts
    facts.vault = _vault_from_plan(vaults[0][1], vaults[0][2])
    if live_vault and _live(bundle, vault_id) is not None:
        facts.vault = _vault_from_live(_live(bundle, vault_id))

    for name, after, _ in by_type.get("azurerm_role_assignment", []):
        role = after.get("role_definition_name")
        if not role:
            role = ROLE_BY_ID.get(str(after.get("role_definition_id", "")).rsplit("/", 1)[-1].lower())
        item = Assignment(
            after.get("principal_id"), role, after.get("scope"), after.get("condition"), ("tf", name)
        )
        facts.assignments.append(item)
        facts.planned.append(item)

    for name, after, unknown in by_type.get("azurerm_private_endpoint", []):
        connection = (after.get("private_service_connection") or [{}])[0]
        if not same(connection.get("private_connection_resource_id"), vault_id):
            continue
        if "vault" not in (connection.get("subresource_names") or []):
            continue
        zones = [z for group in after.get("private_dns_zone_group") or [] for z in group.get("private_dns_zone_ids", [])]
        subnet = None if unknown.get("subnet_id") or connection.get("is_manual_connection") else after.get("subnet_id")
        facts.endpoints.append({"name": name, "subnet": subnet, "zones": [z.lower() for z in zones]})

    for _, after, _ in by_type.get("azurerm_virtual_network_peering", []):
        here, there = after.get("id"), after.get("remote_virtual_network_id")
        if here and there and after.get("allow_virtual_network_access") is not False:
            facts.peerings.add((here.lower().split("/virtualnetworkpeerings/")[0], there.lower()))

    for _, after, _ in by_type.get("azurerm_private_dns_zone_virtual_network_link", []):
        if after.get("virtual_network_id") and after.get("private_dns_zone_id"):
            facts.links.append((after["private_dns_zone_id"].lower(), after["virtual_network_id"].lower()))

    for resource in predicted:
        kind, rid = resource.get("type", "").lower(), resource.get("id", "")
        properties = resource.get("properties") or {}
        if kind.endswith("privatednszones/virtualnetworklinks"):
            net = (properties.get("virtualNetwork") or {}).get("id")
            if net:
                facts.links.append((rid.lower().split("/virtualnetworklinks/")[0], net.lower()))
        elif kind.endswith("virtualnetworks/virtualnetworkpeerings"):
            there = (properties.get("remoteVirtualNetwork") or {}).get("id")
            if there and properties.get("allowVirtualNetworkAccess") is not False:
                facts.peerings.add((rid.lower().split("/virtualnetworkpeerings/")[0], there.lower()))
        elif kind == "microsoft.devopsinfrastructure/pools":
            network = (properties.get("fabricProfile") or {}).get("networkProfile") or {}
            facts.pools[resource["name"]] = network.get("subnetId")
        elif kind == "microsoft.authorization/roleassignments":
            guid = str(properties.get("roleDefinitionId", "")).rsplit("/", 1)[-1].lower()
            scope = resource.get("scope") or rid[: rid.lower().find(_ASSIGNMENTS)]
            facts.assignments.append(
                Assignment(
                    properties.get("principalId"),
                    ROLE_BY_ID.get(guid),
                    scope,
                    properties.get("condition"),
                    ("bicep", guid),
                )
            )

    web_apps = {name: (after, unknown) for name, after, unknown in by_type.get("azurerm_linux_web_app", [])}
    for service in register["services"]:
        principal, subnet, place = service.get("principal_id"), service.get("subnet_id"), "subnet"
        if "resource" in service:
            after, unknown = web_apps.get(service["resource"].split(".")[1], ({}, {}))
            identity = after.get("identity") or [{}]
            principal = (identity[0] if isinstance(identity, list) else identity).get("principal_id")
            subnet = after.get("virtual_network_subnet_id")
            if not after or unknown.get("virtual_network_subnet_id"):
                place = UNKNOWN
        elif "pipeline" in service:
            how, name = _pool(bundle["yml"])
            subnet = facts.pools.get(name) if how == "pool" else None
            # A declared pool without a network of its own runs in Microsoft's; an undeclared one is a guess.
            if how == UNKNOWN or (how == "pool" and name not in facts.pools):
                place = UNKNOWN
        if live_places and service.get("azure_id") and _live(bundle, service["azure_id"]) is not None:
            subnet, place = _live(bundle, service["azure_id"]).get("virtualNetworkSubnetId"), "subnet"
        facts.services[service["key"]] = {**service, "principal": principal, "subnet": subnet, "place": place}
    return facts
