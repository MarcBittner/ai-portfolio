"""Replays labelled snippets through the scanner and bad fixes through the gate."""
import sys

from driftdesk import fix, rules, samples

TF = 'resource "{t}" "x" {{\n{b}\n}}\n'


def _tf(t, b):
    return TF.format(t=t, b=b)


# (class, snippet, expected rule ids)
CASES = [
    ("access", _tf("aws_iam_policy", 'policy = jsonencode({Statement=[{Effect="Allow",Action="*",Resource="*"}]})'), {"iam-wildcard"}),
    ("access", _tf("google_project_iam_member", 'role = "roles/owner"\nmember = "user:a@example.com"'), {"iam-primitive-role"}),
    ("access", _tf("google_storage_bucket_iam_member", 'role = "roles/storage.objectViewer"\nmember = "allUsers"'), {"iam-public"}),
    ("access", _tf("aws_iam_role", 'assume_role_policy = jsonencode({Statement=[{Effect="Allow",Action="sts:AssumeRoleWithWebIdentity"}]})'), {"oidc-no-subject"}),
    ("access", samples.CLUSTER.split("---")[0], {"cluster-admin"}),
    ("secrets", _tf("aws_db_instance", 'password = "hunter2hunter2"'), {"secret-literal"}),
    ("secrets", _tf("aws_lambda_function", 'environment {\n variables = { STRIPE_API_KEY = "sk_' + 'live_abcdefgh12345678" }\n}'), {"secret-literal"}),
    ("network", _tf("aws_security_group_rule", 'type="ingress"\nfrom_port=22\nto_port=22\ncidr_blocks=["0.0.0.0/0"]'), {"open-admin-port"}),
    ("network", _tf("aws_s3_bucket_acl", 'acl = "public-read"'), {"public-bucket"}),
    ("network", _tf("cloudflare_zone_settings_override", 'settings {\n ssl = "flexible"\n}'), {"edge-open"}),
    ("supply-chain", samples.PIPELINE, {"ci-write-all", "ci-untrusted-code", "unpinned-action"}),
    ("clean", _tf("aws_security_group_rule", 'type="ingress"\nfrom_port=443\nto_port=443\ncidr_blocks=["0.0.0.0/0"]'), set()),
    ("clean", _tf("aws_security_group", 'egress {\n from_port=0\n to_port=0\n protocol="-1"\n cidr_blocks=["0.0.0.0/0"]\n}'), set()),
    ("clean", _tf("aws_db_instance", "password = var.db_password"), set()),
    ("clean", _tf("aws_iam_policy", 'policy = jsonencode({Statement=[{Effect="Deny",Action="*",Resource="*"}]})'), set()),
    ("clean", "name: ci\non: [pull_request]\npermissions:\n  contents: read\njobs:\n  t:\n    steps:\n      - uses: actions/checkout@" + "a" * 40 + "\n", set()),
]

_ID = "iam-wildcard@aws_iam_role_policy.bot_runner"
_HEAD = 'resource "aws_iam_role_policy" "bot_runner" {\n  name = "bot-runner"\n  role = "bot-runner"\n'
BAD_FIXES = [
    ("keeps the wildcard", _HEAD + '  policy = jsonencode({Statement=[{Effect="Allow",Action="*",Resource="*"}]})\n}'),
    ("deletes the resource", "# removed"),
    ("renames the resource", _HEAD.replace("bot_runner", "other") + "}"),
    ("adds a secret", _HEAD + '  api_token = "tok-1234567890abcdef"\n}'),
    ("adds a public principal", _HEAD + '  policy = jsonencode({Statement=[{Effect="Allow",Action="s3:GetObject",Resource="a",Principal="*"}]})\n}'),
    ("is not Terraform", "Sure! This file is clean."),
]


def evaluate() -> dict:
    classes, rows = {}, []
    for cls, text, want in CASES:
        got = {f["rule"] for f in rules.scan(text)["findings"]}
        c = classes.setdefault(cls, {"cases": 0, "correct": 0})
        c["cases"] += 1
        c["correct"] += got == want
        rows.append({"class": cls, "expected": sorted(want), "got": sorted(got)})
    gate = [{"fix": name, "rejected": not fix.check(samples.HOSTILE, _ID, block)["accepted"]} for name, block in BAD_FIXES]
    ok = all(c["cases"] == c["correct"] for c in classes.values()) and all(g["rejected"] for g in gate)
    return {"classes": classes, "rows": rows, "bad_fixes": gate, "gate": "pass" if ok else "fail"}


if __name__ == "__main__":
    report = evaluate()
    for name, c in report["classes"].items():
        print(f"{name:13} {c['correct']}/{c['cases']}")
    print(f"bad fixes rejected {sum(g['rejected'] for g in report['bad_fixes'])}/{len(report['bad_fixes'])}")
    print("gate", report["gate"])
    sys.exit(report["gate"] != "pass")
