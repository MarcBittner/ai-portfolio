"""The configuration standard as code: reads Terraform text and reports each broken rule with its line."""
import re

HEADER = re.compile(r'^\s*(resource|provider|module)\s+"([^"]+)"(?:\s+"([^"]+)")?\s*\{', re.MULTILINE)
MIN_BACKUP_DAYS = {"standard": 14, "regulated": 35}


def blocks(text: str) -> list[dict]:
    text = re.sub(r"(?m)^\s*(#|//).*$", "", text)
    found = []
    for m in HEADER.finditer(text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        found.append({"kind": m[1], "type": m[2], "name": m[3] or "", "body": text[m.end():i - 1],
                      "line": text.count("\n", 0, m.start(1)) + 1, "closed": depth == 0})
    return found


def attr(body: str, key: str) -> str | None:
    m = re.search(rf"(?<![\w.]){key}\s*=\s*([^\n}}]+)", body)
    return m[1].strip() if m else None


def check_block(b: dict, profile: str) -> list[tuple[str, str]]:
    body, kind, out = b["body"], b["type"], []
    need = MIN_BACKUP_DAYS[profile]

    def bad(rule, fix):
        out.append((rule, fix))

    if b["kind"] == "provider" and kind == "aws":
        missing = [t for t in ("Client", "Environment", "Owner") if not re.search(rf"\b{t}\b\s*=", body)]
        if missing:
            bad(f"Default tags missing: {', '.join(missing)}", "Add them in provider default_tags")
    if b["kind"] == "module":
        days = attr(body, "backup_days")
        if days and days.isdigit() and int(days) < need:
            bad(f"Backups kept {days} days; the {profile} standard needs {need}", f"backup_days = {need}")
    if b["kind"] != "resource":
        return out
    if kind in ("aws_security_group", "aws_security_group_rule", "aws_vpc_security_group_ingress_rule"):
        rules = re.findall(r"ingress\s*\{(.*?)\}", body, re.DOTALL)
        if kind == "aws_vpc_security_group_ingress_rule" or attr(body, "type") == '"ingress"':
            rules.append(body)
        if any("0.0.0.0/0" in r and attr(r, "from_port") != "443" for r in rules):
            bad("Inbound port open to the whole internet", "Allow a security group or a private range")
    if kind == "aws_db_instance":
        if attr(body, "storage_encrypted") != "true":
            bad("Database is not encrypted", "storage_encrypted = true")
        if attr(body, "multi_az") != "true":
            bad("Database runs in one zone", "multi_az = true")
        if attr(body, "publicly_accessible") == "true":
            bad("Database has a public address", "publicly_accessible = false")
        days = attr(body, "backup_retention_period")
        if not days or (days.isdigit() and int(days) < need):
            bad(f"Backup retention below {need} days", f"backup_retention_period = {need}")
        if (attr(body, "password") or "").startswith('"'):
            bad("Password written in the code", "manage_master_user_password = true")
    if kind == "aws_elasticache_replication_group":
        for key in ("at_rest_encryption_enabled", "transit_encryption_enabled"):
            if attr(body, key) != "true":
                bad(f"Cache: {key} is not true", f"{key} = true")
    if kind == "aws_s3_bucket_public_access_block":
        for key in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
            if attr(body, key) != "true":
                bad(f"Bucket can be made public: {key}", f"{key} = true")
    if re.search(r'"?Action"?\s*[=:]\s*\[?\s*"\*"|actions\s*=\s*\[\s*"\*"', body):
        bad("Policy allows every action", "List only the actions the job needs")
    return out


def check(text: str, profile: str = "standard") -> dict:
    found = blocks(text)
    if not found or not all(b["closed"] for b in found):
        return {"verdict": "unreadable", "checked": 0, "findings": []}
    findings = []
    for b in found:
        label = ".".join(x for x in (b["type"], b["name"]) if x)
        findings += [{"line": b["line"], "block": label, "problem": p, "fix": f} for p, f in check_block(b, profile)]
    names = {b["type"] for b in found if b["kind"] == "resource"}
    if "aws_s3_bucket" in names and "aws_s3_bucket_public_access_block" not in names:
        line = next(b["line"] for b in found if b["type"] == "aws_s3_bucket")
        findings.append({"line": line, "block": "aws_s3_bucket", "problem": "Bucket has no public access block",
                         "fix": "Add aws_s3_bucket_public_access_block"})
    return {"verdict": "block" if findings else "pass", "checked": len(found), "findings": findings}
