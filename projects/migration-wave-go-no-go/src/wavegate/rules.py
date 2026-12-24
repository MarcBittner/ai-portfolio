"""The baseline: what is checked, who fixes it, how long it takes and what the Terraform change is."""

from collections.abc import Callable
from dataclasses import dataclass

from . import graph as g
from .estate import SHARED, Estate, Resource
from .register import Register

IAP_RANGE = "35.235.240.0/20"
DIGEST = "@sha256:"


@dataclass(frozen=True)
class Rule:
    title: str
    discipline: str
    hours: float
    refs: str
    why: str


RULES: dict[str, Rule] = {
    "ING-ALL": Rule("Service open on its own address", "Cloud", 10, "NIST SC-7", "Traffic skips the load balancer, so no edge policy sees it."),
    "BUCKET-PUBLIC": Rule("Bucket may be made public", "Cloud", 2, "CIS GCP 5.1, 5.2", "One wrong grant would publish the files."),
    "IAM-PROJECT": Rule("Broad role on the whole project", "Identity", 3, "CIS GCP 1.5, 1.6; NIST AC-6", "The holder can act as every service account in the project, or give itself the right to."),
    "SA-KEY": Rule("Long-lived service account key", "Identity", 4, "CIS GCP 1.4; NIST IA-5", "A copied key works from anywhere until someone deletes it."),
    "SQL-OPEN": Rule("Database reachable without private, encrypted access", "Cloud", 3, "CIS GCP 6.4, 6.6", "The database has a public address or accepts plain connections."),
    "KMS": Rule("Restricted data without our own key", "Cloud", 5, "NIST SC-12, SC-28", "Access cannot be cut by disabling a key we hold."),
    "PERIMETER": Rule("Restricted data outside the enforced perimeter", "Cloud", 8, "NIST SC-7, AC-4", "A stolen credential could copy the data to a project outside."),
    "AUDIT": Rule("Reads of restricted data are not logged", "Cloud", 2, "CIS GCP 2.1; NIST AU-2", "The SIEM cannot see who read the data."),
    "FW-ADMIN": Rule("Admin port open to every address", "Network", 3, "CIS GCP 3.6, 3.7", "Port 22 or 3389 is scanned within minutes."),
    "SEGMENT": Rule("Wider reach into the data center than designed", "Network", 9, "NIST AC-4, SC-7", "A break-in here moves on to systems that are not part of the wave."),
    "VM-IP": Rule("Virtual machine with an external address", "Network", 4, "CIS GCP 4.9", "The machine can be addressed from the internet."),
    "GKE-ID": Rule("Pods share the node identity", "Cloud", 10, "CIS GKE 5.2; NIST AC-6", "Any pod can use the rights of the whole node."),
    "GKE-API": Rule("Cluster control plane open to every address", "Cloud", 4, "CIS GKE 5.6; NIST SC-7", "The Kubernetes API answers the internet."),
    "IMG-TAG": Rule("Image not pinned by digest", "AppSec", 2, "NIST SI-7", "What was scanned may not be what runs."),
    "DEFAULT-SA": Rule("Runs as the default service account", "Identity", 3, "CIS GCP 4.1; NIST AC-6", "The default account is shared and often holds broad rights."),
    "ACCESS": Rule("Access that is not in the approved design", "Identity", 2, "NIST AC-3, CM-3", "Nobody reviewed this access, so nobody weighed it."),
    "REVIEW": Rule("No approved design review", "Architecture", 6, "NIST SA-8, RA-3", "There is no threat model to check the build against."),
    "VULN": Rule("Flaw that must be patched before cutover", "AppSec", 4, "NIST SI-2, RA-5", "It is exploited in the wild on a public service, or its fix date has passed."),
    "UNREAD": Rule("Access that cannot be read yet", "Identity", 0, "NIST AC-3", "The export does not say who can reach what, so nobody can clear it."),
    "NOT-BUILT": Rule("The export holds nothing for it", "Cloud", 0, "NIST CM-6", "The workload is in the wave, but nobody can check what is not there."),
}
CONTROL = Rule("Put the promised control in place", "Cloud", 5, "", "")


@dataclass
class Raw:
    rule: str
    workload: str
    address: str
    evidence: str


@dataclass(frozen=True)
class Change:
    text: str
    terraform: str
    apply: Callable[[Estate], None]


def digest_of(image: str) -> str:
    return image.partition(DIGEST)[2]


def images(r: Resource) -> list[str]:
    return [b["image"] for b in r.blocks("template.containers") if isinstance(b.get("image"), str)]


def ports_include(rule: Resource, wanted: set[int]) -> bool:
    for a in rule.blocks("allow"):
        if a.get("protocol") not in {"tcp", "6", "all"}:
            continue
        ports = [str(p) for p in a.get("ports") or []]
        if not ports:
            return True
        for p in ports:
            low, _, high = p.partition("-")
            if low.isdigit() and any(int(low) <= w <= int(high if high.isdigit() else low) for w in wanted):
                return True
    return False


def in_perimeter(estate: Estate, project: str, service: str, numbers: dict[str, str]) -> bool:
    known = {p.text("project_id"): str(p.get("number")) for p in estate.of("google_project") if p.get("number")} | numbers
    names = {f"projects/{known.get(project)}", f"projects/{project}"}
    return any(names & set(p.strings("status.resources")) and service in p.strings("status.restricted_services") for p in estate.of("google_access_context_manager_service_perimeter"))


def reads_logged(estate: Estate, project: str, service: str) -> bool:
    return any(
        c.project == project and c.text("service") in {"allServices", service} and any(b.get("log_type") == "DATA_READ" for b in c.blocks("audit_log_config"))
        for c in estate.of("google_project_iam_audit_config")
    )


STORE_SERVICE = {
    "google_storage_bucket": "storage.googleapis.com",
    "google_sql_database_instance": "sqladmin.googleapis.com",
    "google_secret_manager_secret": "secretmanager.googleapis.com",
    "google_bigquery_dataset": "bigquery.googleapis.com",
}


KEY_FIELDS = {
    "google_storage_bucket": ["encryption.default_kms_key_name"],
    "google_sql_database_instance": ["encryption_key_name"],
    "google_secret_manager_secret": ["replication.auto.customer_managed_encryption.kms_key_name", "replication.user_managed.replicas.customer_managed_encryption.kms_key_name"],
    "google_bigquery_dataset": ["default_encryption_configuration.kms_key_name"],
}


def customer_key(store: Resource) -> bool:
    return any(store.get(f) for f in KEY_FIELDS[store.type])


def baseline(estate: Estate, reg: Register) -> list[Raw]:
    out: list[Raw] = []
    seen: set[tuple[str, str]] = set()

    def add(rule: str, r: Resource, evidence: str) -> None:
        if (rule, r.address) not in seen:
            seen.add((rule, r.address))
            out.append(Raw(rule, r.workload, r.address, evidence))

    designs = {d.workload: d for d in reg.designs}
    for s in estate.of(g.RUN):
        if s.text("ingress") in {"INGRESS_TRAFFIC_ALL", ""}:
            add("ING-ALL", s, 'ingress = "INGRESS_TRAFFIC_ALL"')
        for image in images(s):
            if not digest_of(image):
                add("IMG-TAG", s, f'image = "{image}"')
    for host in estate.of(g.RUN, g.VM, "google_container_node_pool"):
        accounts = [host.text("node_config.service_account")] if host.type == "google_container_node_pool" else g.runs_as(host, estate)
        if host.type == g.VM and not host.get("service_account"):
            continue
        account = next((a for a in accounts if a), "")
        if not account or account.endswith("-compute@developer.gserviceaccount.com"):
            add("DEFAULT-SA", host, f"service account = {account or 'not set'}")
    for grant in g.grants(estate):
        r = grant.resource
        if not grant.readable:
            add("UNREAD", r, "role, member or scope is only known after apply")
        elif grant.level in {"project", "everywhere"} and grant.role in g.ACT_AS:
            add("IAM-PROJECT", r, f"{grant.role} on {grant.scope if grant.level == 'project' else 'a folder or the organization'} for {grant.member}")
        elif grant.level == "bucket" and grant.member in g.ANYONE:
            add("BUCKET-PUBLIC", r, f"{grant.role} for {grant.member}")
    # Which open rule meets which machine cannot be worked out without the network.
    late = "network is only known after apply. Name the network in the code, or check the state"
    for f in estate.of("google_compute_firewall"):
        if f.text("direction") != "EGRESS" and f.blocks("allow") and g.WORLD & set(f.strings("source_ranges")) and f.pending("network"):
            add("UNREAD", f, late)
    hybrid = bool(g.hybrid_networks(estate))
    for vm in estate.of(g.VM):
        if vm.pending("network_interface.network") and (hybrid or any(n.get("access_config") or n.get("ipv6_access_config") for n in vm.blocks("network_interface"))):
            add("UNREAD", vm, late)
    for host, path in [(c, "network") for c in estate.of(g.CLUSTER)] + [(s, "template.vpc_access.network_interfaces.network") for s in estate.of(g.RUN)]:
        if hybrid and host.pending(path):
            add("UNREAD", host, late)
    for key in estate.of("google_service_account_key"):
        add("SA-KEY", key, f"user-managed key for {g.last(key.text('service_account_id')) or 'a service account'}")
    for b in estate.of("google_storage_bucket"):
        if b.text("public_access_prevention") != "enforced" or b.get("uniform_bucket_level_access") is not True:
            add("BUCKET-PUBLIC", b, f"public_access_prevention = {b.text('public_access_prevention') or 'inherited'}, uniform access = {b.get('uniform_bucket_level_access')}")
    for db in estate.of("google_sql_database_instance"):
        ip = "settings.ip_configuration."
        public = db.get(ip + "ipv4_enabled") is not False
        plain = db.text(ip + "ssl_mode") not in {"ENCRYPTED_ONLY", "TRUSTED_CLIENT_CERTIFICATE_REQUIRED"}
        if public or plain:
            add("SQL-OPEN", db, f"ipv4_enabled = {db.get(ip + 'ipv4_enabled')}, ssl_mode = {db.text(ip + 'ssl_mode') or 'not set'}")
    for store in estate.of(*g.STORES):
        if not g.sensitive(store):
            continue
        label = f"data_class = {g.data_class(store)}"
        if not customer_key(store):
            later = any(store.pending(f) for f in KEY_FIELDS[store.type])
            add("KMS", store, f"{label}, {'its key is only known after apply' if later else 'no customer-managed key'}")
        service = STORE_SERVICE[store.type]
        if not in_perimeter(estate, store.project, service, reg.project_numbers):
            add("PERIMETER", store, f"{label}, {store.project or 'its project'} is in no enforced perimeter for {service}")
        if not reads_logged(estate, store.project, service.replace("sqladmin", "cloudsql")):
            add("AUDIT", store, f"{label}, DATA_READ logs are off in {store.project or 'its project'}")
    for f in estate.of("google_compute_firewall"):
        if f.text("direction") != "EGRESS" and f.get("disabled") is not True and g.WORLD & set(f.strings("source_ranges")) and ports_include(f, {22, 3389}):
            add("FW-ADMIN", f, "source_ranges = 0.0.0.0/0 on port 22 or 3389")
    for host in estate.of(g.VM, g.RUN, g.CLUSTER):
        design = designs.get(host.workload)
        extra = g.within(g.datacenter_reach(estate, host, reg.onprem_ranges), design.onprem if design else [])
        if extra:
            shown = ", ".join(map(str, extra[:3])) + (f" and {len(extra) - 3} more" if len(extra) > 3 else "")
            size = sum(n.num_addresses for n in extra)
            whole = g.nets(reg.onprem_ranges)
            if size >= sum(n.num_addresses for n in whole) - 256:
                shown = ", ".join(map(str, whole))
            add("SEGMENT", host, f"may open connections to {shown} ({size:,} addresses the design does not list)")
    for vm in estate.of(g.VM):
        if any(n.get("access_config") for n in vm.blocks("network_interface")):
            add("VM-IP", vm, "network_interface has an access_config")
    for c in estate.of(g.CLUSTER):
        if c.get("enable_autopilot") is not True and not c.text("workload_identity_config.workload_pool"):
            add("GKE-ID", c, "no workload_identity_config")
        blocks = c.blocks("master_authorized_networks_config")
        ranges = {b.get("cidr_block") for b in c.blocks("master_authorized_networks_config.cidr_blocks")}
        if c.get("private_cluster_config.enable_private_endpoint") is not True and (not blocks or ranges & g.WORLD):
            add("GKE-API", c, "public endpoint, open to every address")
    return out


def tf(address: str, body: str) -> str:
    kind, name = address.split("[")[0].split(".")[-2:]
    return f'# {address}\nresource "{kind}" "{name}" {{\n{body}\n}}'


SIGN_AS_ITSELF = """# delete this grant, then only if it must sign as itself:
resource "google_service_account_iam_member" "signer_self" {
  service_account_id = google_service_account.<own>.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = google_service_account.<own>.member
}"""
DENY_EGRESS = """resource "google_compute_firewall" "datacenter_deny" {
  direction          = "EGRESS"
  priority           = 1
  destination_ranges = [%s]
  deny {
    protocol = "all"
  }
}
# and at priority 0 an allow rule for %s"""


def drop(address: str) -> Callable[[Estate], None]:
    def apply(e: Estate) -> None:
        e.resources = [r for r in e.resources if r.address != address]

    return apply


def put(address: str, path: str, value: object) -> Callable[[Estate], None]:
    def apply(e: Estate) -> None:
        r = e.at(address)
        if r:
            r.set(path, value)

    return apply


def each(*steps: Callable[[Estate], None]) -> Callable[[Estate], None]:
    def apply(e: Estate) -> None:
        for s in steps:
            s(e)

    return apply


def grow(*new: Resource) -> Callable[[Estate], None]:
    return lambda e: e.resources.extend(new)


def change_for(rule: str, address: str, estate: Estate, reg: Register) -> Change | None:
    r = estate.at(address)
    if r is None:
        return None
    if rule == "ING-ALL":
        value = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
        return Change("Accept traffic only through the load balancer, and move callers to its address", tf(address, f'  ingress = "{value}"'), put(address, "ingress", value))
    if rule == "BUCKET-PUBLIC" and r.type == "google_storage_bucket":
        body = '  public_access_prevention    = "enforced"\n  uniform_bucket_level_access = true'
        return Change("Forbid public access on the bucket", tf(address, body), each(put(address, "public_access_prevention", "enforced"), put(address, "uniform_bucket_level_access", True)))
    if rule == "BUCKET-PUBLIC":
        return Change("Remove the public grant", f"# {address}\n# delete this grant", drop(address))
    if rule == "IAM-PROJECT":
        text = "Take the role off the project. If the service must sign, grant it on its own account only"
        snippet = f"# {address}\n{SIGN_AS_ITSELF}"
        return Change(text, snippet, drop(address))
    if rule == "SA-KEY":
        return Change(
            "Delete the key and let the caller use workload identity federation",
            f'# {address}\n# delete the key, then:\nresource "google_iam_workload_identity_pool_provider" "caller" {{\n  # trust the caller\'s own token issuer\n}}',
            drop(address),
        )
    if rule == "SQL-OPEN":
        body = '  settings {\n    ip_configuration {\n      ipv4_enabled = false\n      ssl_mode     = "TRUSTED_CLIENT_CERTIFICATE_REQUIRED"\n    }\n  }'
        ip = "settings.ip_configuration."
        return Change(
            "Close the public address and require client certificates",
            tf(address, body),
            each(put(address, ip + "ipv4_enabled", False), put(address, ip + "ssl_mode", "TRUSTED_CLIENT_CERTIFICATE_REQUIRED")),
        )
    if rule == "KMS":
        path = {
            "google_storage_bucket": "encryption.default_kms_key_name",
            "google_sql_database_instance": "encryption_key_name",
            "google_secret_manager_secret": "replication.auto.customer_managed_encryption.kms_key_name",
            "google_bigquery_dataset": "default_encryption_configuration.kms_key_name",
        }[r.type]
        return Change("Encrypt with a key we hold. A database must be created again for this", tf(address, f"  # {path}\n  # = google_kms_crypto_key.<workload>.id"), put(address, path, "key"))
    if rule == "PERIMETER":
        number = reg.project_numbers.get(r.project) or r.project
        body = f'  use_explicit_dry_run_spec = false\n  status {{\n    resources           = [..., "projects/{number}"]\n    restricted_services = [..., "{STORE_SERVICE[r.type]}"]\n  }}'
        ring = Resource(
            f"fix.perimeter.{address}", "google_access_context_manager_service_perimeter", SHARED, {"status": [{"resources": [f"projects/{number}"], "restricted_services": [STORE_SERVICE[r.type]]}]}
        )
        return Change(
            f"Read the dry-run denials for {r.project}, allow the real callers, then enforce the perimeter",
            f'resource "google_access_context_manager_service_perimeter" "..." {{\n{body}\n}}',
            grow(ring),
        )
    if rule == "AUDIT":
        log = Resource(f"fix.audit.{address}", "google_project_iam_audit_config", SHARED, {"project": r.project, "service": "allServices", "audit_log_config": [{"log_type": "DATA_READ"}]})
        return Change(
            f"Turn on data access logs in {r.project}",
            f'resource "google_project_iam_audit_config" "reads" {{\n  project = "{r.project}"\n  service = "allServices"\n  audit_log_config {{\n    log_type = "DATA_READ"\n  }}\n}}',
            grow(log),
        )
    if rule == "FW-ADMIN":
        design = next((d for d in reg.designs if d.workload == r.workload), None)
        ranges = (design.partner_ranges if design else []) or [IAP_RANGE]
        shown = ", ".join(f'"{x}"' for x in ranges)
        return Change(f"Admit only {', '.join(ranges)}", tf(address, f"  source_ranges = [{shown}]"), put(address, "source_ranges", ranges))
    if rule == "SEGMENT":
        design = next((d for d in reg.designs if d.workload == r.workload), None)
        allowed = design.onprem if design else []
        rules = []
        for network, tags in g.attached_networks(r):
            base = {"network": network, "project": r.project, "direction": "EGRESS", "target_tags": tags, "target_service_accounts": [] if tags else g.runs_as(r, estate)}
            # Priorities 0 and 1 so that the check also holds where a wider allow rule already exists.
            if allowed:
                rules.append(Resource(f"fix.allow.{address}.{network}", "google_compute_firewall", r.workload, base | {"priority": 0, "destination_ranges": allowed, "allow": [{"protocol": "tcp"}]}))
            rules.append(
                Resource(f"fix.deny.{address}.{network}", "google_compute_firewall", r.workload, base | {"priority": 1, "destination_ranges": reg.onprem_ranges, "deny": [{"protocol": "all"}]})
            )
        body = DENY_EGRESS % (", ".join(f'"{x}"' for x in reg.onprem_ranges), ", ".join(allowed) or "nothing")
        return Change(f"Deny egress to the data center except {', '.join(allowed) or 'nothing'}", body, grow(*rules))
    if rule == "VM-IP":
        return Change(
            "Remove the external address and publish through a load balancer",
            tf(address, "  network_interface {\n    # no access_config\n  }"),
            lambda e: [n.pop("access_config", None) for n in (e.at(address) or r).blocks("network_interface")] and None,
        )
    if rule == "GKE-ID":
        return Change(
            "Turn on Workload Identity and give each pod its own account",
            tf(address, f'  workload_identity_config {{\n    workload_pool = "{r.project}.svc.id.goog"\n  }}'),
            put(address, "workload_identity_config.workload_pool", f"{r.project}.svc.id.goog"),
        )
    if rule == "GKE-API":
        return Change(
            "Use the private endpoint only", tf(address, "  private_cluster_config {\n    enable_private_endpoint = true\n  }"), put(address, "private_cluster_config.enable_private_endpoint", True)
        )
    if rule in {"IMG-TAG", "VULN"}:
        text = "Pin the scanned digest" if rule == "IMG-TAG" else "Rebuild on the fixed package, scan again and deploy by digest"

        def rebuilt(e: Estate) -> None:
            for c in (e.at(address) or r).blocks("template.containers"):
                c["image"] = f"rebuilt{DIGEST}after-fix"

        return Change(text, tf(address, f'  template {{\n    containers {{\n      image = "...{DIGEST}<digest of the clean build>"\n    }}\n  }}'), rebuilt)
    if rule == "DEFAULT-SA":
        path = {g.RUN: "template.service_account", g.VM: "service_account.email"}.get(r.type, "node_config.service_account")
        own = f"dedicated-{g.last(r.name)}@{r.project}.iam.gserviceaccount.com"
        return Change("Give it a service account of its own", tf(address, f'  # {path}\n  # = "{own}"'), put(address, path, own))
    if rule == "ACCESS":
        return Change("Remove this access, or bring it to a design review", f"# {address}\n# delete this grant", drop(address))
    return None
