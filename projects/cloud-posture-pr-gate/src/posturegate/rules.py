"""The policy as code. Each rule finds a problem and proposes the smallest fix."""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

import yaml

from .blocks import Block

CONTROLS = {
    "CC6.1": "Logical access to data and systems is restricted",
    "CC6.6": "Systems are protected from threats outside their boundary",
    "CC6.7": "Data is protected when stored and moved",
    "CC6.8": "Unauthorized software and privilege are prevented",
}


@dataclass
class Context:
    """What the rules know beyond the changed block."""

    blocks: list[Block]
    usage: dict[str, dict]


@dataclass
class Finding:
    rule: str
    title: str
    severity: str
    address: str
    path: str
    why: str
    soc2: str
    gdpr: bool
    fix: str
    needs_owner: str = ""


@dataclass
class Rule:
    id: str
    title: str
    severity: str
    soc2: str
    gdpr: bool
    why: str
    check: Callable[[Block, Context], bool]
    fix: Callable[[Block, Context], tuple[str, str]]


POLICY = re.compile(r"(policy\s*=\s*<<-?(\w+)\n)(.*?)(\n\s*\2\b)", re.S)
OPEN = re.compile(r'"(0\.0\.0\.0/0|::/0)"')
PAB = (
    "block_public_acls",
    "block_public_policy",
    "ignore_public_acls",
    "restrict_public_buckets",
)


def _s3_public(b: Block, _: Context) -> bool:
    if b.kind in ("aws_s3_bucket", "aws_s3_bucket_acl"):
        return bool(re.search(r'\bacl\s*=\s*"public-read(-write)?"', b.text))
    if b.kind == "aws_s3_bucket_public_access_block":
        return any(not re.search(rf"\b{k}\s*=\s*true\b", b.text) for k in PAB)
    return False


def _s3_fix(b: Block, _: Context) -> tuple[str, str]:
    if b.kind != "aws_s3_bucket_public_access_block":
        return re.sub(r'"public-read(-write)?"', '"private"', b.text), ""
    text = b.text
    for key in PAB:
        if re.search(rf"\b{key}\s*=", text):
            text = re.sub(rf"(\b{key}\s*=\s*)\S+", r"\g<1>true", text)
        else:
            text = text[: text.rstrip().rfind("}")] + f"  {key} = true\n}}"
    return text, ""


def statements(b: Block) -> list[dict] | None:
    m = POLICY.search(b.text)
    if not m:
        return None
    try:
        doc = json.loads(m[3])
        found = doc["Statement"]
    except (ValueError, KeyError, TypeError):
        return None
    found = found if isinstance(found, list) else [found]
    return [s for s in found if isinstance(s, dict)]


def _listed(value) -> list:
    return value if isinstance(value, list) else [value]


def _wide(statement: dict) -> bool:
    if statement.get("Effect") != "Allow":
        return False
    if "NotAction" in statement:
        return True
    actions = [str(a) for a in _listed(statement.get("Action", []))]
    if any(a == "*" or a.startswith("iam:*") for a in actions):
        return True
    return "*" in _listed(statement.get("Resource")) and any("*" in a for a in actions)


def _iam_wide(b: Block, _: Context) -> bool:
    if not b.kind.startswith("aws_iam_") or "policy" not in b.text:
        return False
    found = statements(b)
    if found is None:
        return bool(re.search(r'(Action|actions)\W+\[?\s*"\*"', b.text))
    return any(_wide(s) for s in found)


def _iam_fix(b: Block, ctx: Context) -> tuple[str, str]:
    seen = ctx.usage.get(b.address)
    if not seen or not POLICY.search(b.text):
        return b.text, "No access log for this role. The owner must list its actions."
    doc = {
        "Version": "2012-10-17",
        "Statement": [
            {"Effect": "Allow", "Action": seen["actions"], "Resource": seen["resources"]}
        ],
    }
    body = "\n".join("    " + line for line in json.dumps(doc, indent=2).splitlines())
    return POLICY.sub(lambda m: m[1] + body + m[4], b.text, count=1), ""


def _net_open(b: Block, _: Context) -> bool:
    aws = b.kind in ("aws_security_group", "aws_security_group_rule")
    if not aws and b.kind != "google_compute_firewall":
        return False
    if re.search(r'type\s*=\s*"egress"|direction\s*=\s*"EGRESS"', b.text):
        return False
    chunks = (
        re.findall(r"\bingress\s*\{[^{}]*\}", b.text)
        if b.kind == "aws_security_group"
        else [b.text]
    )
    for chunk in chunks:
        if not OPEN.search(chunk):
            continue
        ports = re.findall(r"(?:from_port|to_port)\s*=\s*(\d+)", chunk)
        ports += re.findall(r'ports\s*=\s*\[\s*"(\d+)"', chunk)
        if not ports or any(p not in ("80", "443") for p in ports):
            return True
    return False


def _net_fix(b: Block, _: Context) -> tuple[str, str]:
    return OPEN.sub('"10.0.0.0/8"', b.text), ""


def _no_waf(b: Block, ctx: Context) -> bool:
    if b.kind not in ("aws_lb", "aws_alb"):
        return False
    if re.search(r"\binternal\s*=\s*true\b", b.text):
        return False
    if re.search(r'load_balancer_type\s*=\s*"network"', b.text):
        return False
    ref = re.compile(rf"\b{b.kind}\.{re.escape(b.name)}\.arn\b")
    return not any(
        o.kind == "aws_wafv2_web_acl_association" and ref.search(o.text)
        for o in ctx.blocks
    )


def _waf_fix(b: Block, _: Context) -> tuple[str, str]:
    added = (
        f'\n\nresource "aws_wafv2_web_acl_association" "{b.name}" {{\n'
        f"  resource_arn = {b.kind}.{b.name}.arn\n"
        "  web_acl_arn  = var.edge_web_acl_arn # managed rules and per-IP rate limit\n"
        "}"
    )
    return b.text + added, ""


def _gcs_public(b: Block, _: Context) -> bool:
    return b.kind.startswith("google_storage_bucket_iam") and bool(
        re.search(r'"all(Authenticated)?Users"', b.text)
    )


def _gcs_fix(b: Block, _: Context) -> tuple[str, str]:
    text = re.sub(
        r'"all(Authenticated)?Users"',
        '"serviceAccount:${var.reader_service_account}"',
        b.text,
    )
    return text, ""


def _unencrypted(b: Block, _: Context) -> bool:
    key = {"aws_db_instance": "storage_encrypted", "aws_ebs_volume": "encrypted"}
    return b.kind in key and not re.search(rf"\b{key[b.kind]}\s*=\s*true\b", b.text)


def _encrypt_fix(b: Block, _: Context) -> tuple[str, str]:
    key = "storage_encrypted" if b.kind == "aws_db_instance" else "encrypted"
    text = re.sub(rf"\n\s*{key}\s*=.*", "", b.text).rstrip()
    return text[:-1].rstrip() + f"\n  {key} = true\n}}", ""


def _pod(obj) -> dict:
    if not isinstance(obj, dict):
        return {}
    if "containers" in obj:
        return obj
    for value in obj.values():
        found = _pod(value)
        if found:
            return found
    return {}


def _privileged(b: Block, _: Context) -> bool:
    if b.path.endswith(".tf"):
        return False
    pod = _pod(yaml.safe_load(b.text))
    if not pod:
        return False
    if pod.get("hostNetwork") or pod.get("hostPID"):
        return True
    containers = (pod.get("containers") or []) + (pod.get("initContainers") or [])
    for c in containers:
        sc = (c or {}).get("securityContext") or {}
        if sc.get("privileged") or sc.get("allowPrivilegeEscalation"):
            return True
    return False


def _priv_fix(b: Block, _: Context) -> tuple[str, str]:
    obj = yaml.safe_load(b.text)
    pod = _pod(obj)
    pod.pop("hostNetwork", None)
    pod.pop("hostPID", None)
    for c in (pod.get("containers") or []) + (pod.get("initContainers") or []):
        sc = c.setdefault("securityContext", {})
        sc.update(privileged=False, allowPrivilegeEscalation=False, runAsNonRoot=True)
    return yaml.safe_dump(obj, sort_keys=False).rstrip(), ""


RULES = [
    Rule("S3-PUBLIC", "Storage bucket is open to the internet", "critical", "CC6.1",
         True, "Anyone can read the objects, including recordings of people.",
         _s3_public, _s3_fix),
    Rule("GCS-PUBLIC", "Cloud Storage bucket grants access to everyone", "critical",
         "CC6.1", True, "allUsers makes every object readable without signing in.",
         _gcs_public, _gcs_fix),
    Rule("IAM-WIDE", "IAM role can do far more than its job", "critical", "CC6.1",
         False, "One stolen credential would reach every resource the wildcard covers.",
         _iam_wide, _iam_fix),
    Rule("NET-OPEN", "Firewall opens a non-web port to the internet", "high", "CC6.6",
         False, "Admin and database ports exposed to the world are scanned in minutes.",
         _net_open, _net_fix),
    Rule("LB-NO-WAF", "Public load balancer has no WAF", "high", "CC6.6",
         False, "Nothing filters hostile requests or rate limits a flood.",
         _no_waf, _waf_fix),
    Rule("DATA-PLAIN", "Data store is not encrypted at rest", "high", "CC6.7",
         True, "A copied snapshot or disk is readable as it stands.",
         _unencrypted, _encrypt_fix),
    Rule("K8S-PRIV", "Pod can take over its node", "high", "CC6.8",
         False, "A privileged or host-network pod turns one app bug into node access.",
         _privileged, _priv_fix),
]
