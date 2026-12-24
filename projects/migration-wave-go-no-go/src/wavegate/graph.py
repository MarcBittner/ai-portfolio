"""Who can reach what: public entries, service accounts, stores and the data center."""

import ipaddress
import json
from collections.abc import Iterator
from dataclasses import dataclass

from .estate import Estate, Resource

ANYONE = {"allUsers", "allAuthenticatedUsers"}
WORLD = {"0.0.0.0/0", "::/0"}
PROJECT_WIDE = {"roles/owner", "roles/editor"}
# Roles that let the holder give itself any other role.
GRANTERS = {
    "roles/resourcemanager.projectIamAdmin",
    "roles/resourcemanager.folderIamAdmin",
    "roles/resourcemanager.organizationAdmin",
    "roles/iam.securityAdmin",
}
# Roles that let the holder become another service account, or run code as it.
ACT_AS = (
    PROJECT_WIDE
    | GRANTERS
    | {
        "roles/iam.serviceAccountTokenCreator",
        "roles/iam.serviceAccountUser",
        "roles/iam.serviceAccountKeyAdmin",
        "roles/iam.serviceAccountAdmin",
    }
)
STORES = {
    "google_storage_bucket": "bucket",
    "google_sql_database_instance": "sql",
    "google_secret_manager_secret": "secret",
    "google_bigquery_dataset": "dataset",
}
READERS = {
    "bucket": PROJECT_WIDE
    | {
        "roles/viewer",
        "roles/storage.admin",
        "roles/storage.objectAdmin",
        "roles/storage.objectUser",
        "roles/storage.objectViewer",
        "roles/storage.legacyObjectReader",
        "roles/storage.legacyObjectOwner",
    },
    "sql": PROJECT_WIDE | {"roles/cloudsql.admin", "roles/cloudsql.editor", "roles/cloudsql.client"},
    "secret": {"roles/owner", "roles/secretmanager.admin", "roles/secretmanager.secretAccessor"},
    "dataset": PROJECT_WIDE | {"roles/viewer", "roles/bigquery.admin", "roles/bigquery.dataOwner", "roles/bigquery.dataEditor", "roles/bigquery.dataViewer"},
}
RUN = "google_cloud_run_v2_service"
VM = "google_compute_instance"
CLUSTER = "google_container_cluster"


@dataclass(frozen=True)
class Grant:
    resource: Resource
    role: str
    member: str
    level: str  # project, everywhere, account, bucket, run, secret, dataset or other
    scope: str
    readable: bool = True


@dataclass(frozen=True)
class Step:
    """One hop an intruder takes. `resources` are the settings that allow it."""

    to: str
    text: str
    resource: Resource
    workload: str


def last(path: str) -> str:
    return path.rstrip("/").split("/")[-1]


def level_of(r: Resource) -> tuple[str, str]:
    kind = r.type
    if kind.startswith("google_project_iam"):
        return "project", r.project
    if kind.startswith(("google_folder_iam", "google_organization_iam")):
        return "everywhere", "*"
    if kind.startswith("google_service_account_iam"):
        return "account", last(r.text("service_account_id"))
    if kind.startswith("google_storage_bucket_iam"):
        return "bucket", last(r.text("bucket"))
    if kind.startswith("google_cloud_run_v2_service_iam"):
        return "run", r.name
    if kind.startswith("google_secret_manager_secret_iam"):
        return "secret", last(r.text("secret_id"))
    if kind.startswith("google_bigquery_dataset_iam"):
        return "dataset", r.text("dataset_id")
    return "other", r.address


def grants(estate: Estate) -> Iterator[Grant]:
    for r in estate.resources:
        if not r.type.endswith(("_iam_member", "_iam_binding", "_iam_policy")):
            continue
        level, scope = level_of(r)
        pairs: list[tuple[str, str]] = []
        if r.type.endswith("_iam_member"):
            pairs = [(r.text("role"), r.text("member"))]
        elif r.type.endswith("_iam_binding"):
            pairs = [(r.text("role"), m) for m in r.strings("members")] or [("", "")]
        else:
            try:
                bindings = json.loads(r.text("policy_data")).get("bindings", [])
                pairs = [(b["role"], m) for b in bindings for m in b.get("members", [])]
            except (ValueError, KeyError, TypeError, AttributeError):
                pairs = [("", "")]
        for role, member in pairs:
            yield Grant(r, role, member, level, scope, bool(role and member and scope))


def email(r: Resource) -> str:
    if r.text("email"):
        return r.text("email")
    return f"{r.text('account_id')}@{r.project}.iam.gserviceaccount.com" if r.text("account_id") else ""


def project_of(account: str) -> str:
    domain = account.partition("@")[2]
    return domain.removesuffix(".iam.gserviceaccount.com") if domain.endswith(".iam.gserviceaccount.com") else ""


def runs_as(r: Resource, estate: Estate) -> list[str]:
    if r.type == RUN:
        return [a for a in [r.text("template.service_account")] if a]
    if r.type == VM:
        return [a for a in [r.text("service_account.email")] if a]
    pools = [p for p in estate.of("google_container_node_pool") if last(p.text("cluster")) == r.name and p.workload == r.workload]
    return [a for a in dict.fromkeys(p.text("node_config.service_account") for p in [r, *pools]) if a]


def data_class(store: Resource) -> str:
    for path in ("labels", "settings.user_labels", "effective_labels"):
        labels = store.get(path)
        if isinstance(labels, dict) and labels.get("data_class"):
            return str(labels["data_class"])
    return "unlabelled"


def sensitive(store: Resource) -> bool:
    return data_class(store) in {"restricted", "unlabelled"}


def store_id(store: Resource) -> str:
    return store.name or store.text("secret_id") or store.text("dataset_id") or store.address


def store_key(store: Resource) -> str:
    return f"{store.workload}/{store_id(store)}"


def opens(grant: Grant, store: Resource) -> bool:
    kind = STORES[store.type]
    if not grant.readable or grant.role not in READERS[kind] | GRANTERS:
        return False
    if grant.level == "everywhere":
        return True
    if grant.level == "project":
        return grant.scope == store.project
    return grant.level == kind and grant.scope == store_id(store)


def becomes(grant: Grant, account: str) -> bool:
    if not grant.readable or grant.role not in ACT_AS or grant.member == f"serviceAccount:{account}":
        return False
    if grant.level == "everywhere":
        return True
    if grant.level == "project":
        return grant.scope == project_of(account)
    return grant.level == "account" and grant.scope == account


def public_grants(held: list[Grant], service: Resource) -> list[Resource]:
    return [x.resource for x in held if x.level == "run" and x.member in ANYONE and x.scope == service.name and x.resource.project == service.project]


def behind_balancer(estate: Estate, service: Resource) -> Resource | None:
    endpoint = next((n for n in estate.of("google_compute_region_network_endpoint_group") if n.text("cloud_run.service") == service.name and n.project == service.project), None)
    if endpoint is None:
        return None
    return next((b for b in estate.of("google_compute_backend_service") if b.workload == endpoint.workload and b.text("load_balancing_scheme").startswith("EXTERNAL")), None)


def rule_hits(rule: Resource, network: str, project: str, tags: list[str], accounts: list[str]) -> bool:
    if rule.get("disabled") is True or last(rule.text("network")) != last(network) or rule.project != project:
        return False
    if not rule.strings("target_tags") and not rule.strings("target_service_accounts"):
        return True
    return bool(set(rule.strings("target_tags")) & set(tags) or set(rule.strings("target_service_accounts")) & set(accounts))


def open_inbound(estate: Estate, vm: Resource) -> list[Resource]:
    """Inbound allow rules that let the whole internet reach a VM with an external address."""
    nics = vm.blocks("network_interface")
    networks = [n.get("network") for n in nics if n.get("access_config") or n.get("ipv6_access_config")]
    return [
        f
        for f in estate.of("google_compute_firewall")
        if f.text("direction") != "EGRESS"
        and f.blocks("allow")
        and WORLD & set(f.strings("source_ranges"))
        and any(isinstance(n, str) and rule_hits(f, n, vm.project, vm.strings("tags"), runs_as(vm, estate)) for n in networks)
    ]


@dataclass(frozen=True)
class Entry:
    host: Resource
    resource: Resource
    text: str
    how: str  # "balancer", "direct" or "firewall"


def entries(estate: Estate, held: list[Grant]) -> list[Entry]:
    out: list[Entry] = []
    held = [x for x in held if x.level == "run"]
    for s in estate.of(RUN):
        if not public_grants(held, s) and s.get("invoker_iam_disabled") is not True:
            continue
        if s.text("ingress") in {"INGRESS_TRAFFIC_ALL", ""}:
            out.append(Entry(s, s, "anyone may call its run.app address, with no sign-in", "direct"))
        elif s.text("ingress") == "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" and (lb := behind_balancer(estate, s)):
            out.append(Entry(s, lb, "published through an external load balancer", "balancer"))
    for vm in estate.of(VM):
        out += [Entry(vm, f, f"firewall rule {f.name} admits every address", "firewall") for f in open_inbound(estate, vm)]
    return out


Net = ipaddress.IPv4Network


def nets(values: list[str]) -> list[Net]:
    out = []
    for v in values:
        try:
            net = ipaddress.ip_network(v, strict=False)
        except ValueError:
            continue
        if isinstance(net, Net):
            out.append(net)
    return out


def carve(pool: list[Net], cut: Net) -> tuple[list[Net], list[Net]]:
    """Split a set of ranges into the part inside `cut` and the part outside it."""
    inside: list[Net] = []
    outside: list[Net] = []
    for net in pool:
        if net.subnet_of(cut):
            inside.append(net)
        elif cut.subnet_of(net):
            inside.append(cut)
            outside += list(net.address_exclude(cut))
        else:
            outside.append(net)
    return inside, outside


def hybrid_networks(estate: Estate) -> set[tuple[str, str]]:
    routers = {(r.name, r.project): last(r.text("network")) for r in estate.of("google_compute_router")}
    found = {(last(g.text("network")), g.project) for g in estate.of("google_compute_ha_vpn_gateway", "google_compute_vpn_gateway")}
    for link in estate.of("google_compute_interconnect_attachment", "google_compute_vpn_tunnel"):
        network = routers.get((last(link.text("router")), link.project))
        if network:
            found.add((network, link.project))
    return found


def attached_networks(r: Resource) -> list[tuple[str, list[str]]]:
    if r.type == RUN:
        blocks = r.blocks("template.vpc_access.network_interfaces")
        return [(b["network"], [t for t in b.get("tags") or [] if isinstance(t, str)]) for b in blocks if isinstance(b.get("network"), str)]
    if r.type == CLUSTER:
        return [(r.text("network"), [])] if r.text("network") else []
    return [(b["network"], r.strings("tags")) for b in r.blocks("network_interface") if isinstance(b.get("network"), str)]


def datacenter_reach(estate: Estate, host: Resource, ranges: list[str]) -> list[Net]:
    """The data center addresses a host may open connections to, after the egress rules."""
    hybrid = hybrid_networks(estate)
    accounts = runs_as(host, estate)
    reached: list[Net] = []
    for network, tags in attached_networks(host):
        if (last(network), host.project) not in hybrid:
            continue
        pool = nets(ranges)
        rules = [f for f in estate.of("google_compute_firewall") if f.text("direction") == "EGRESS" and rule_hits(f, network, host.project, tags, accounts)]

        def order(f: Resource) -> tuple[int, bool]:
            priority = f.get("priority")
            return (priority if isinstance(priority, int) else 1000, not f.blocks("deny"))

        for f in sorted(rules, key=order):
            for dest in nets(f.strings("destination_ranges") or ["0.0.0.0/0"]):
                if f.blocks("allow"):
                    inside, pool = carve(pool, dest)
                    reached += inside
                elif any(d.get("protocol") == "all" for d in f.blocks("deny")):
                    _, pool = carve(pool, dest)
        reached += pool  # Google Cloud allows all egress that no rule denies.
    return list(ipaddress.collapse_addresses(reached))


def within(reach: list[Net], allowed: list[str]) -> list[Net]:
    """The part of the reach that the design does not allow."""
    for a in nets(allowed):
        _, reach = carve(reach, a)
    return list(ipaddress.collapse_addresses(reach))
