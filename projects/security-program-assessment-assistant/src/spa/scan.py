"""Rule-based reader for a customer's Terraform and Kubernetes manifests.

Input is one text with files separated by `### file: <name>` lines. Every finding carries the file, line and the
exact text it came from, so a reviewer can reproduce it. Comments are blanked before matching (line numbers kept).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

import yaml

SEVERITY = {5: "high", 4: "high", 3: "medium", 2: "low", 1: "low"}
FILE_MARK = re.compile(r"^### file:\s*(\S+)\s*$", re.M)


@dataclass
class Finding:
    rule: str
    control: str
    resource: str
    file: str
    line: int
    evidence: str
    why: str
    fix: str

    def dict(self) -> dict:
        return asdict(self)


RULES = {
    "s3-no-encryption": ("ENC-REST", "Bucket has no server-side encryption configuration.",
                         "Add an aws_s3_bucket_server_side_encryption_configuration with a KMS key."),
    "s3-public-access": ("DATA-PUBLIC", "Bucket has no public access block, or the block lets public ACLs or policies through.",
                         "Add aws_s3_bucket_public_access_block with all four settings true."),
    "sg-admin-open": ("NET-ADMIN", "SSH or RDP is open to the whole internet.",
                      "Restrict to the VPN range or remove the rule and use a session manager."),
    "rds-unencrypted": ("ENC-REST", "Database storage is not encrypted.", "Set storage_encrypted = true (needs a restore for existing instances)."),
    "rds-public": ("NET-PUBDB", "Database has a public endpoint.", "Set publicly_accessible = false and place it in private subnets."),
    "rds-backup-short": ("BCP-BACKUP", "Backup retention is under 7 days.", "Set backup_retention_period to 7 or more."),
    "iam-wildcard": ("IAM-LEAST", "Policy allows every action on every resource.", "Scope Action and Resource to what the role needs."),
    "kms-no-rotation": ("KEY-ROT", "Key rotation is not enabled.", "Set enable_key_rotation = true."),
    "no-cloudtrail": ("LOG-AUDIT", "The cloud account has no audit trail defined.", "Add a multi-region aws_cloudtrail writing to a locked bucket."),
    "k8s-privileged": ("K8S-PRIV", "Container runs privileged or on the host network.", "Drop privileged and hostNetwork; add only the capabilities needed."),
    "k8s-image-unpinned": ("CHG-MGMT", "Image has no version tag or uses latest, so a deploy is not reproducible.", "Pin the image to a version or digest."),
    "k8s-secret-in-manifest": ("SEC-MGMT", "A Secret with literal values is committed in a manifest.", "Move the value to a secrets manager and reference it."),
    "k8s-no-netpol": ("NET-SEG", "Workloads are defined but no NetworkPolicy exists.", "Add a default-deny NetworkPolicy per namespace."),
}


def split_files(text: str) -> list[tuple[str, str]]:
    marks = list(FILE_MARK.finditer(text))
    if not marks:
        return [("main.tf", text)]
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((m.group(1), text[m.end() + 1:end]))
    return out


def _blank_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), src, flags=re.S)
    out = []
    for line in src.split("\n"):
        out.append(re.sub(r"(?<![\"':])(#|//).*$", "", line) if "#" in line or "//" in line else line)
    return "\n".join(out)


def hcl_resources(src: str) -> list[dict]:
    """Top-level `resource "type" "name" { ... }` blocks with brace matching."""
    res = []
    for m in re.finditer(r'^\s*resource\s+"([\w-]+)"\s+"([\w-]+)"\s*\{', src, re.M):
        depth, i = 1, m.end()
        while i < len(src) and depth:
            depth += {"{": 1, "}": -1}.get(src[i], 0)
            i += 1
        res.append({"type": m.group(1), "name": m.group(2), "body": src[m.end():i - 1],
                    "line": src.count("\n", 0, m.start()) + 1 + (1 if src[m.start()] == "\n" else 0),
                    "body_line": src.count("\n", 0, m.end()) + 1})
    return res


def _attr(body: str, name: str) -> str | None:
    m = re.search(rf"^\s*{name}\s*=\s*([^\n]+)", body, re.M)
    return m.group(1).strip().strip('"') if m else None


def _line_of(res: dict, pattern: str) -> tuple[int, str]:
    lines = res["body"].split("\n")
    for alt in pattern.split(";"):
        for off, ln in enumerate(lines):
            if re.search(alt, ln):
                return res["body_line"] + off, ln.strip()
    return res["line"], f'resource "{res["type"]}" "{res["name"]}"'


def scan_terraform(files: list[tuple[str, str]]) -> list[Finding]:
    res = []
    for fname, raw in files:
        res += [dict(r, file=fname) for r in hcl_resources(_blank_comments(raw))]
    out: list[Finding] = []

    def add(rule: str, r: dict, pattern: str) -> None:
        ctl, why, fix = RULES[rule]
        line, ev = _line_of(r, pattern)
        out.append(Finding(rule, ctl, f'{r["type"]}.{r["name"]}', r["file"], line, ev, why, fix))

    def referenced(kind: str, bucket: str) -> list[dict]:
        return [x for x in res if x["type"] == kind and re.search(rf"aws_s3_bucket\.{re.escape(bucket)}\b", x["body"])]

    for r in res:
        t, body = r["type"], r["body"]
        if t == "aws_s3_bucket":
            if not referenced("aws_s3_bucket_server_side_encryption_configuration", r["name"]) \
                    and "server_side_encryption_configuration" not in body:
                add("s3-no-encryption", r, r"bucket\s*=")
            pab = referenced("aws_s3_bucket_public_access_block", r["name"])
            if not pab or any(_attr(p["body"], k) != "true" for p in pab
                              for k in ("block_public_acls", "block_public_policy")):
                add("s3-public-access", pab[0] if pab else r,
                    r"block_public_(acls|policy)\s*=\s*false" if pab else r"bucket\s*=")
        elif t in ("aws_security_group", "aws_security_group_rule"):
            blocks = re.findall(r"ingress\s*\{(.*?)\}", body, re.S) if t == "aws_security_group" else (
                [body] if _attr(body, "type") == "ingress" else [])
            for blk in blocks:
                lo, hi = _attr(blk, "from_port"), _attr(blk, "to_port")
                if lo is None or hi is None or not (lo.isdigit() and hi.isdigit()):
                    continue
                open_world = re.search(r'"(0\.0\.0\.0/0|::/0)"', blk)
                if open_world and any(int(lo) <= p <= int(hi) for p in (22, 3389)):
                    add("sg-admin-open", r, r"cidr_blocks")
        elif t == "aws_db_instance":
            if _attr(body, "storage_encrypted") != "true":
                add("rds-unencrypted", r, r"storage_encrypted;identifier")
            if _attr(body, "publicly_accessible") == "true":
                add("rds-public", r, r"publicly_accessible")
            days = _attr(body, "backup_retention_period")
            if days is not None and days.isdigit() and int(days) < 7:
                add("rds-backup-short", r, r"backup_retention_period")
        elif t in ("aws_iam_policy", "aws_iam_role_policy") and re.search(
                r'"Action"\s*[:=]\s*\[?\s*"\*"', body) and re.search(r'"Resource"\s*[:=]\s*\[?\s*"\*"', body):
            add("iam-wildcard", r, r'"Action"')
        elif t == "aws_kms_key" and _attr(body, "enable_key_rotation") != "true":
            add("kms-no-rotation", r, r"enable_key_rotation;description")
    if res and not any(r["type"] == "aws_cloudtrail" for r in res):
        ctl, why, fix = RULES["no-cloudtrail"]
        out.append(Finding("no-cloudtrail", ctl, "(account)", res[0]["file"], 1,
                           f"{len(res)} resources defined, none of type aws_cloudtrail", why, fix))
    return out


def _containers(doc: dict) -> list[tuple[dict, dict]]:
    spec = (doc.get("spec") or {})
    pod = (spec.get("template") or {}).get("spec") or (spec if doc.get("kind") == "Pod" else {})
    return [(pod, c) for c in (pod.get("containers") or [])]


def _find_line(raw: str, pattern: str, after: int = 0) -> tuple[int, str]:
    lines = raw.split("\n")
    for i in range(max(after, 0), len(lines)):
        if re.search(pattern, lines[i]):
            return i + 1, lines[i].strip()
    return 1, ""


def scan_k8s(fname: str, raw: str) -> list[Finding]:
    out: list[Finding] = []
    try:
        docs = [d for d in yaml.safe_load_all(raw) if isinstance(d, dict)]
    except yaml.YAMLError:
        return out
    kinds = {d.get("kind") for d in docs}
    seen_names: dict[str, int] = {}

    def add(rule: str, name: str, pattern: str) -> None:
        ctl, why, fix = RULES[rule]
        start = seen_names.get(name, 0)
        line, ev = _find_line(raw, pattern, start)
        out.append(Finding(rule, ctl, name, fname, line, ev, why, fix))

    for d in docs:
        kind, name = d.get("kind", "?"), (d.get("metadata") or {}).get("name", "?")
        rid = f"{kind}/{name}"
        seen_names[rid] = _find_line(raw, rf"^\s*name:\s*{re.escape(name)}\s*$")[0] - 1
        if kind == "Secret" and (d.get("stringData") or d.get("data")):
            add("k8s-secret-in-manifest", rid, r"stringData:|^data:")
        for pod, c in _containers(d):
            sc = c.get("securityContext") or {}
            if sc.get("privileged") is True:
                add("k8s-privileged", rid, r"privileged:\s*true")
            elif pod.get("hostNetwork") is True:
                add("k8s-privileged", rid, r"hostNetwork:\s*true")
            image = str(c.get("image", ""))
            tag = image.rsplit(":", 1)[1] if re.search(r":[^/]+$", image) else ""
            if "@sha256:" not in image and tag in ("", "latest"):
                add("k8s-image-unpinned", rid, rf"image:\s*{re.escape(image)}")
    if kinds & {"Deployment", "StatefulSet", "Pod"} and "NetworkPolicy" not in kinds:
        ctl, why, fix = RULES["k8s-no-netpol"]
        out.append(Finding("k8s-no-netpol", ctl, "(namespace)", fname, 1, "no kind: NetworkPolicy in the bundle", why, fix))
    return out


def scan(text: str) -> list[Finding]:
    parts = split_files(text)
    out: list[Finding] = []
    for name, body in parts:
        if name.endswith((".yaml", ".yml")):
            out += scan_k8s(name, body)
    out += scan_terraform([(n, t) for n, t in parts if n.endswith(".tf")])
    return out
