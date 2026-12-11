"""Static checks over Terraform text. Block-level regexes, not a parser: good enough to gate a demo
and honest about it (the README says tflint/checkov are the production tools)."""

from __future__ import annotations

import re
import sys
from dataclasses import asdict, dataclass

BLOCK = re.compile(r'^resource\s+"(\w+)"\s+"(\w+)"\s*\{', re.M)
TAGGABLE = {"aws_instance", "aws_db_instance", "aws_security_group", "aws_ecs_service", "aws_emr_cluster",
            "aws_redshift_cluster", "aws_efs_file_system", "aws_sagemaker_notebook_instance", "aws_elasticache_replication_group"}

RULES = {
    "TAG": "Missing Environment/Owner tags: nobody can be paged or billed",
    "ENC": "Storage not encrypted",
    "OPEN": "Ingress open to the internet on a non-web port",
    "SECRET": "Hard-coded credential in code",
    "IMDS": "Instance metadata allows IMDSv1",
    "PUBDB": "Database or warehouse reachable from the internet",
    "BACKUP": "Database backup retention under 7 days",
    "AMI": "Hard-coded AMI id that will rot",
}


@dataclass
class Finding:
    rule: str
    resource: str
    detail: str

    def public(self) -> dict:
        return {**asdict(self), "title": RULES[self.rule]}


def blocks(text: str) -> list[tuple[str, str, str]]:
    out, ms = [], list(BLOCK.finditer(text))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out.append((m.group(1), m.group(2), text[m.start():end]))
    return out


def lint(text: str) -> list[Finding]:
    f: list[Finding] = []
    for rtype, name, body in blocks(text):
        res = f"{rtype}.{name}"
        if rtype in TAGGABLE and not (re.search(r"\bEnvironment\b", body) and re.search(r"\bOwner\b", body)):
            f.append(Finding("TAG", res, "no Environment and Owner in tags"))
        if rtype == "aws_db_instance" and not re.search(r"storage_encrypted\s*=\s*true", body):
            f.append(Finding("ENC", res, "storage_encrypted is not true"))
        if rtype == "aws_redshift_cluster" and not re.search(r"\bencrypted\s*=\s*true", body):
            f.append(Finding("ENC", res, "encrypted is not true"))
        if rtype == "aws_instance":
            if not re.search(r"root_block_device\s*\{[^}]*encrypted\s*=\s*true", body, re.S):
                f.append(Finding("ENC", res, "root volume not encrypted"))
            if not re.search(r'http_tokens\s*=\s*"required"', body):
                f.append(Finding("IMDS", res, 'metadata_options.http_tokens is not "required"'))
            if re.search(r'\bami\s*=\s*"ami-', body):
                f.append(Finding("AMI", res, "AMI id is a literal; resolve it from SSM or a data source"))
        if rtype == "aws_security_group":
            for ing in re.finditer(r"ingress\s*\{(.*?)\n\s*\}", body, re.S):
                blk = ing.group(1)
                port = re.search(r"from_port\s*=\s*(\d+)", blk)
                if '"0.0.0.0/0"' in blk and port and int(port.group(1)) not in (80, 443):
                    f.append(Finding("OPEN", res, f"port {port.group(1)} open to 0.0.0.0/0"))
        if rtype in ("aws_db_instance", "aws_redshift_cluster") and re.search(r"publicly_accessible\s*=\s*true", body):
            f.append(Finding("PUBDB", res, "publicly_accessible = true"))
        if rtype == "aws_db_instance":
            m = re.search(r"backup_retention_period\s*=\s*(\d+)", body)
            if not m or int(m.group(1)) < 7:
                f.append(Finding("BACKUP", res, f"backup_retention_period is {m.group(1) if m else 'unset'}"))
        for sm in re.finditer(r'(password|secret_key|access_key)\s*=\s*"([^"$]{3,})"', body):
            f.append(Finding("SECRET", res, f"{sm.group(1)} is a string literal"))
    return f


if __name__ == "__main__":
    with open(sys.argv[1]) as fh:
        found = lint(fh.read())
    for x in found:
        print(f"{x.rule} {x.resource}: {x.detail}")
    sys.exit(1 if found else 0)
