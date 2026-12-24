"""Credential inventory for the fictional tutor, ranked for migration, and a rotation that can be refused."""

# id, name, where it lives now, age in days, consumers, what a leak exposes (1-5)
ROWS = [
    ("openai", "OpenAI API key", "repository .env file", 410, ["tutor-api (Ireland)", "tutor-api (Singapore)", "scoring-worker"], 4),
    ("db", "PostgreSQL password", "plain Kubernetes Secret", 388, ["tutor-api (Ireland)", "tutor-api (Singapore)", "billing"], 5),
    ("aws-ci", "AWS access key for deploys", "GitHub Actions variable", 602, ["deploy workflow"], 5),
    ("azure", "Azure OpenAI key", "plain Kubernetes Secret", 205, ["tutor-api (Tokyo)"], 3),
    ("vertex", "Vertex AI service account key", "repository file", 317, ["scoring-worker"], 4),
    ("eleven", "ElevenLabs key", "plain Kubernetes Secret", 143, ["speech-synth"], 3),
    ("pay", "Payment webhook secret", "repository .env file", 271, ["billing"], 5),
    ("cdn", "Cloudflare API token", "GitHub Actions variable", 96, ["deploy workflow"], 4),
    ("mongo", "MongoDB connection string", "AWS Secrets Manager", 64, ["content-api"], 4),
]
EXPOSURE = {
    "repository .env file": 3,
    "repository file": 3,
    "GitHub Actions variable": 2,
    "plain Kubernetes Secret": 1.5,
    "AWS Secrets Manager": 0.5,
}


def inventory() -> list[dict]:
    rows = [
        {
            "id": i, "name": n, "stored": s, "age_days": a, "consumers": c, "impact": x,
            "risk": round(x * EXPOSURE[s] * (1 + a / 365), 1),
        }
        for i, n, s, a, c, x in ROWS
    ]
    return sorted(rows, key=lambda r: -r["risk"])


def get(secret_id: str) -> dict:
    return next(r for r in inventory() if r["id"] == secret_id)


def manifests(secret_id: str) -> dict:
    row = get(secret_id)
    tf_name = secret_id.replace("-", "_")
    terraform = (
        f'resource "aws_kms_key" "{tf_name}" {{\n  enable_key_rotation = true\n}}\n\n'
        f'resource "aws_secretsmanager_secret" "{tf_name}" {{\n  name       = "tutor/prod/{secret_id}"\n'
        f"  kms_key_id = aws_kms_key.{tf_name}.arn\n}}\n\n"
        f'data "aws_iam_policy_document" "read_{tf_name}" {{\n  statement {{\n'
        '    actions   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]\n'
        f"    resources = [aws_secretsmanager_secret.{tf_name}.arn]\n  }}\n"
        f'  statement {{\n    actions   = ["kms:Decrypt"]\n    resources = [aws_kms_key.{tf_name}.arn]\n  }}\n}}\n'
    )
    external = (
        "apiVersion: external-secrets.io/v1\nkind: ExternalSecret\nmetadata:\n"
        f"  name: {secret_id}\n  namespace: tutor\nspec:\n  refreshInterval: 5m\n  secretStoreRef:\n"
        "    name: aws-secrets-manager\n    kind: ClusterSecretStore\n  target:\n"
        f"    name: {secret_id}\n  data:\n    - secretKey: value\n      remoteRef:\n        key: tutor/prod/{secret_id}\n"
    )
    return {"name": row["name"], "terraform": terraform, "external_secret": external}


def audit_log(secret_id: str, leaked_use: bool) -> list[dict]:
    home = "10.20.4.18 (cluster)"
    log = [
        {"time": "02:14", "source": home, "action": "normal call", "known": True},
        {"time": "02:40", "source": "public repository scan", "action": f"{secret_id} value seen in a commit", "known": False},
        {"time": "02:58", "source": home, "action": "normal call", "known": True},
    ]
    if leaked_use:
        log.append({"time": "03:07", "source": "203.0.113.77 (unknown)", "action": "call with the old value", "known": False})
    return log


PLANNED = ["create", "deploy", "verify", "revoke"]
EMERGENCY = ["revoke", "create", "deploy", "verify"]
TITLES = {
    "create": "Create the new value",
    "deploy": "Sync it to every consumer",
    "verify": "Prove each consumer works on the new value",
    "revoke": "Revoke the old value",
}


def drill(secret_id: str, leaked_use: bool, done: list[str], verified: list[str], action: str | None) -> dict:
    row = get(secret_id)
    order = EMERGENCY if leaked_use else PLANNED
    done = [s for s in order if s in done]
    refused = None
    if action in order and action not in done:
        missing = [c for c in row["consumers"] if c not in verified]
        expected = next(s for s in order if s not in done)
        if action == "revoke" and not leaked_use and missing:
            refused = f"Not revoked: {', '.join(missing)} not yet proven on the new value. Revoking now is an outage."
        elif action != expected:
            refused = f"Out of order: next step is '{TITLES[expected]}'."
        else:
            done.append(action)
            if action == "verify":
                verified = list(row["consumers"])
    complete = len(done) == len(order)
    return {
        "mode": "someone else is using the old value: revoke first and accept a short outage"
        if leaked_use
        else "no outside use seen: overlap old and new, revoke last",
        "steps": [{"id": s, "title": TITLES[s], "done": s in done} for s in order],
        "done": done,
        "verified": verified,
        "consumers": row["consumers"],
        "refused": refused,
        "complete": complete,
        "log": audit_log(secret_id, leaked_use),
    }
