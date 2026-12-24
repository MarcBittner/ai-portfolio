"""Rules for GitHub Actions and Terraform changes. Each finding carries the edit that fixes it."""

import difflib
import re

CHECKOUT_SHA = "11d5960a326750d5838078e36cf38b85af677262"
AWS_SHA = "7474bc4690e29a8392af63c5b98e7449536d5c3a"
PINS = {"actions/checkout@v4": CHECKOUT_SHA, "aws-actions/configure-aws-credentials@v4": AWS_SHA}
SECRET = re.compile(r'(?m)^(\s*)(password|secret_key|api_key|token)(\s*=\s*)"[^"$]{6,}"')


def _workflow(text):
    findings = []

    def found(rule, severity, why, new):
        findings.append({"rule": rule, "severity": severity, "why": why})
        return new

    if re.search(r"(?m)^\s*pull_request_target:", text):
        text = found(
            "pull_request_target", "critical",
            "Code from a fork runs with repository secrets.",
            re.sub(r"(?m)^(\s*)pull_request_target:", r"\1pull_request:", text),
        )
    if "aws-access-key-id" in text:
        text = found(
            "long-lived AWS key", "high",
            "A stored access key works from anywhere until someone rotates it. OIDC issues one per job.",
            re.sub(
                r"(?m)^(\s*)aws-access-key-id:.*\n\s*aws-secret-access-key:.*$",
                r"\1role-to-assume: arn:aws:iam::111122223333:role/tutor-api-deploy",
                text,
            ),
        )
        if "id-token: write" not in text:
            text = re.sub(r"(?m)^jobs:", "permissions:\n  contents: read\n  id-token: write\n\njobs:", text, count=1)
    loose = [u for u in re.findall(r"uses:\s*([\w./-]+@[\w.-]+)", text) if not re.search(r"@[0-9a-f]{40}$", u)]
    if loose:
        new = text
        for use in loose:
            if use in PINS:
                new = new.replace(f"uses: {use}", f"uses: {use.split('@')[0]}@{PINS[use]} # {use.split('@')[1]}")
        unknown = [u for u in loose if u not in PINS]
        note = f" No known commit for {', '.join(unknown)}: pin by hand." if unknown else ""
        text = found("unpinned action", "medium", "A moved tag changes what runs in your pipeline." + note, new)
    if re.search(r"(?m)^\s*pull_request(_target)?:", text) and re.search(r"runs-on:(?!.*ephemeral).*self-hosted", text):
        text = found(
            "shared runner on pull requests", "high",
            "A pull request can leave files or processes behind for the next deploy. Use a runner that lives for one job.",
            re.sub(r"runs-on:.*self-hosted.*", "runs-on: [self-hosted, ephemeral]", text),
        )
    if re.search(r"(?i)\bdeploy", text) and "environment:" not in text:
        text = found(
            "no deployment approval", "medium",
            "Anyone who can merge can ship. A protected environment asks a second person.",
            re.sub(r"(?m)^(\s*)(runs-on:.*)$", r"\1\2\n\1environment: production", text, count=1),
        )
    return text, findings


def _terraform(text):
    findings = []

    def found(rule, severity, why, new):
        findings.append({"rule": rule, "severity": severity, "why": why})
        return new

    if re.search(r'actions\s*=\s*\[\s*"\*"\s*\]', text) or re.search(r'resources\s*=\s*\[\s*"\*"\s*\]', text):
        new = re.sub(r'actions(\s*)=\s*\[\s*"\*"\s*\]', r'actions\1= ["secretsmanager:GetSecretValue"]', text)
        new = re.sub(r'resources(\s*)=\s*\[\s*"\*"\s*\]', r"resources\1= [aws_secretsmanager_secret.tutor_api.arn]", new)
        text = found("wildcard IAM", "critical", "This role can do anything to anything in the account.", new)
    if SECRET.search(text):
        text = found(
            "secret in code", "critical",
            "The value is in Git history now. Move it to a managed secret and rotate it.",
            SECRET.sub(
                lambda m: (
                    f"{m[1]}manage_master_user_password{m[3]}true"
                    if m[2] == "password"
                    else f"{m[1]}{m[2]}{m[3]}data.aws_secretsmanager_secret_version.{m[2]}.secret_string"
                ),
                text,
            ),
        )
    bucket = re.search(r'resource\s+"aws_s3_bucket"\s+"(\w+)"', text)
    if bucket:
        name = bucket[1]
        ref = f"aws_s3_bucket.{name}.id"
        if 'acl    = "public-read"' in text or re.search(r'acl\s*=\s*"public-read', text):
            text = found(
                "public voice bucket", "critical", "Learner recordings are readable by anyone with the address.",
                re.sub(r'(?m)^\s*acl\s*=\s*"public-read.*\n', "", text),
            )
        if "aws_s3_bucket_public_access_block" not in text:
            text = found(
                "no public access block", "high", "One later change could open the bucket.",
                text.rstrip("\n") + f'\n\nresource "aws_s3_bucket_public_access_block" "{name}" {{\n'
                f"  bucket                  = {ref}\n  block_public_acls       = true\n  block_public_policy     = true\n"
                "  ignore_public_acls      = true\n  restrict_public_buckets = true\n}\n",
            )
        if "expiration" not in text:
            text = found(
                "recordings kept forever", "medium", "Voice data you no longer hold cannot leak. Set a retention period.",
                text.rstrip("\n") + f'\n\nresource "aws_s3_bucket_lifecycle_configuration" "{name}" {{\n'
                f'  bucket = {ref}\n  rule {{\n    id     = "expire-recordings"\n    status = "Enabled"\n'
                "    filter {}\n    expiration {\n      days = 30\n    }\n  }\n}\n",
            )
    return text, findings


def check(text: str) -> dict:
    text = text.replace("\r\n", "\n")
    terraform = bool(re.search(r'(?m)^\s*(resource|data|provider|module)\s+"', text))
    fixed, findings = _terraform(text) if terraform else _workflow(text)
    name = "main.tf" if terraform else "deploy.yml"
    diff = "".join(
        difflib.unified_diff(text.splitlines(True), fixed.splitlines(True), f"a/{name}", f"b/{name}", n=2)
    )
    worst = {f["severity"] for f in findings}
    return {
        "kind": "Terraform" if terraform else "GitHub Actions",
        "findings": findings,
        "diff": diff,
        "fixed": fixed,
        "merge": "blocked" if worst & {"critical", "high"} else "allowed with notes" if worst else "allowed",
    }
