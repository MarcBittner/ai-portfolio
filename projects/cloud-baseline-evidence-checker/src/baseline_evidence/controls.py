"""The baseline: each control names its requirement and returns (passed, observed values) for a resource."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from .plan import Resource

WORLD = {"0.0.0.0/0", "::/0"}
ADMIN_PORTS = (22, 3389)
SECRET = re.compile(r"(AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(?i:password|secret|token|api_key)\s*[=:]\s*[^\s\"',$]{6,})")
SECRET_KEY = re.compile(r"(?i)(password|secret|token|api_?key)")
MIN_BACKUP_DAYS = 7


@dataclass(frozen=True)
class Control:
    id: str
    family: str
    title: str
    expected: str
    nist: str
    types: tuple[str, ...]
    check: Callable[[Resource], tuple[bool, dict]]
    systemic: str


def _list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _dicts(value) -> list[dict]:
    return [v for v in _list(value) if isinstance(v, dict)]


def _iam_wildcard(res: Resource):
    doc = res.after.get("policy")
    if isinstance(doc, str):
        try:
            doc = json.loads(doc)
        except json.JSONDecodeError:
            return False, {"policy": "unreadable"}
    if not isinstance(doc, dict):
        return False, {"policy": "unreadable"}
    for i, st in enumerate(_dicts(doc.get("Statement"))):
        if st.get("Effect") == "Allow" and "*" in _list(st.get("Action")) and "*" in _list(st.get("Resource")):
            return False, {"statement": i, "action": "*", "resource": "*"}
    return True, {"wildcard_allow": False}


def _gcp_basic_role(res: Resource):
    role = res.after.get("role")
    return role not in ("roles/owner", "roles/editor"), {"role": role}


def _admin_port(lo, hi) -> bool:
    return any(lo <= port <= hi for port in ADMIN_PORTS)


def _port_range(text) -> tuple[int, int]:
    lo, _, hi = str(text).partition("-")
    try:
        return int(lo), int(hi or lo)
    except ValueError:
        return 0, 65535


def _aws_ingress(res: Resource):
    for rule in _dicts(res.after.get("ingress")):
        cidrs = _list(rule.get("cidr_blocks")) + _list(rule.get("ipv6_cidr_blocks"))
        open_to = [c for c in cidrs if c in WORLD]
        lo, hi = rule.get("from_port"), rule.get("to_port")
        every = str(rule.get("protocol")) == "-1"
        if open_to and (every or (isinstance(lo, int) and isinstance(hi, int) and _admin_port(lo, hi))):
            return False, {"from_port": lo, "to_port": hi, "open_to": open_to}
    return True, {"admin_ports_open_to_world": False}


def _gcp_ingress(res: Resource):
    open_to = [c for c in _list(res.after.get("source_ranges")) if c in WORLD]
    if open_to and res.after.get("direction", "INGRESS") == "INGRESS":
        for allow in _dicts(res.after.get("allow")):
            ports = _list(allow.get("ports"))
            if not ports or any(_admin_port(*_port_range(p)) for p in ports):
                return False, {"ports": ports or "all", "open_to": open_to}
    return True, {"admin_ports_open_to_world": False}


def _embedded_secret(res: Resource):
    hits = []
    for key in ("user_data", "metadata_startup_script"):
        if SECRET.search(str(res.after.get(key) or "")):
            hits.append(key)
    maps = [("metadata", res.after.get("metadata"))]
    maps += [("environment.variables", e.get("variables")) for e in _dicts(res.after.get("environment"))]
    for label, mapping in maps:
        for name, value in (mapping or {}).items() if isinstance(mapping, dict) else []:
            literal = isinstance(value, str) and value and not value.startswith(("arn:", "projects/"))
            if literal and (SECRET_KEY.search(name) or SECRET.search(value)):
                hits.append(f"{label}.{name}")
    # Only the field names are recorded: evidence must never copy the secret.
    return not hits, {"fields_with_literal_secret": hits}


def _imds(res: Resource):
    opts = _dicts(res.after.get("metadata_options"))
    tokens = opts[0].get("http_tokens") if opts else None
    return tokens == "required", {"metadata_options.http_tokens": tokens}


def _s3_public(res: Resource):
    keys = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
    off = [k for k in keys if res.after.get(k) is not True]
    return not off, {"settings_off": off}


def _gcs_public(res: Resource):
    value = res.after.get("public_access_prevention")
    return value == "enforced", {"public_access_prevention": value}


def _backups(res: Resource):
    days = res.after.get("backup_retention_period")
    ok = isinstance(days, int) and days >= MIN_BACKUP_DAYS
    return ok, {"backup_retention_period": days}


def _cert_renewal(res: Resource):
    method = res.after.get("validation_method")
    imported = bool(res.after.get("certificate_body"))
    return method == "DNS" and not imported, {"validation_method": method, "imported": imported}


def _trail(res: Resource):
    seen = {k: res.after.get(k) for k in ("is_multi_region_trail", "enable_log_file_validation")}
    return all(v is True for v in seen.values()), seen


def _owner_tag(res: Resource):
    key = "labels" if res.cloud == "gcp" else "tags"
    tags = res.after.get(key)
    names = sorted(str(k).lower() for k in tags) if isinstance(tags, dict) else []
    return {"owner", "cost_center"} <= set(names), {f"{key}_present": names}


CONTROLS: tuple[Control, ...] = (
    Control("IAM-01", "Identity", "No wildcard IAM policy", "no Allow statement with Action * on Resource *", "AC-6",
            ("aws_iam_policy", "aws_iam_role_policy"), _iam_wildcard,
            "Ship a policy module that takes named actions and ARNs and rejects '*' in a variable validation."),
    Control("IAM-02", "Identity", "No Owner or Editor grants", "a predefined or custom role", "AC-6",
            ("google_project_iam_member", "google_project_iam_binding"), _gcp_basic_role,
            "Set an organization policy and a module allow-list of roles, so basic roles cannot be granted."),
    Control("NET-01", "Network", "No SSH or RDP open to the internet", "admin ports reachable only from the VPN range", "SC-7",
            ("aws_security_group",), _aws_ingress,
            "Replace hand-written ingress blocks with one security group module whose admin source is the VPN range."),
    Control("NET-02", "Network", "No SSH or RDP open to the internet (Google Cloud)", "admin ports reachable only from the VPN or identity proxy range", "SC-7",
            ("google_compute_firewall",), _gcp_ingress,
            "Provide a firewall module that only accepts internal or identity proxy source ranges for admin ports."),
    Control("SEC-01", "Secrets", "No credentials written into configuration", "a reference to a secrets manager, never a literal value", "IA-5",
            ("aws_instance", "aws_lambda_function", "google_compute_instance"), _embedded_secret,
            "Make workloads read secrets at start-up by reference and add this check to pre-merge CI."),
    Control("IMG-01", "Hardening", "Instance metadata requires session tokens", "metadata_options.http_tokens = required", "CM-6",
            ("aws_instance", "aws_launch_template"), _imds,
            "Set IMDSv2 in the shared launch template and the image pipeline test, not per instance."),
    Control("DATA-01", "Data", "S3 public access fully blocked", "all four public access block settings on", "AC-3",
            ("aws_s3_bucket_public_access_block",), _s3_public,
            "Turn on the account-level public access block and keep exceptions in code."),
    Control("DATA-02", "Data", "Storage bucket public access prevented", "public_access_prevention = enforced", "AC-3",
            ("google_storage_bucket",), _gcs_public,
            "Enforce public access prevention with an organization policy on the project."),
    Control("DR-01", "Recovery", "Database backups kept at least seven days", "backup_retention_period of 7 or more", "CP-9",
            ("aws_db_instance",), _backups,
            "Default retention in the database module and schedule a monthly restore rehearsal."),
    Control("TLS-01", "Certificates", "Certificates renew automatically", "DNS-validated, not imported", "SC-17",
            ("aws_acm_certificate",), _cert_renewal,
            "Issue all certificates with DNS validation and alert on days to expiry for any imported one."),
    Control("LOG-01", "Logging", "Audit trail covers all regions and is tamper-evident", "multi-region trail with log file validation", "AU-9",
            ("aws_cloudtrail",), _trail,
            "Create one organization trail in the landing zone and deny member accounts from altering it."),
    Control("COST-01", "Inventory", "Compute has an owner and cost center", "owner and cost_center tags or labels", "CM-8",
            ("aws_instance", "aws_db_instance", "google_compute_instance"), _owner_tag,
            "Set provider default tags and fail the plan when owner or cost_center is missing."),
)
BY_ID = {c.id: c for c in CONTROLS}
