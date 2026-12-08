"""Three synthetic customer engagements. Everything here is fictional.

Credential-shaped values are assembled from fragments so no real-looking secret sits in the source.
"""
from __future__ import annotations

import base64
from typing import Any

AS_OF = "2026-12-01"
ENVS = ("dev", "staging", "prod")


def v(*parts: str) -> str:
    return "".join(parts)


PGS = v("postgres", ":", "//")
RDS = v("redis", ":", "//")


def b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def _log(day: int, rows: list[tuple[str, str, int, str]]) -> list[str]:
    out = []
    for i, (key, folder, code, msg) in enumerate(rows):
        h, m = 9 + i // 6, (i * 9) % 60
        out.append(f"2026-11-{day:02d}T{h:02d}:{m:02d}:11Z GET /api/secrets/raw/{key}?env=prod&path={folder} {code} {msg}")
    return out


_OK = "ok 41ms"
_DENY = "forbidden: identity ci-deploy has no read permission on this folder"

# ---------------------------------------------------------------- alder: clean

_A_DB = v("Jh7", "kq2Vn", "9XpL4wRt")
_A_DEV_DB = v("dev", "-local-", "pw-8Hs2")
_A_STRIPE = v("sk_", "live_", "51NfX8dQp3Lm7ZtYc2VwA9Rb")
_A_STRIPE_TEST = v("sk_", "test_", "51NfX8dQp3Lm7ZtYc2VwA9Rb")
_A_JWT = v("m4Zq", "T8vK1xRw", "p2Nd6YcB")
_A_AWS_ID = v("AKIA", "7QX2LMNP4RTV8WZB")
_A_AWS_SECRET = v("p3Zr8KwQx", "L1vN7yTb", "C5mHd2JfA9sGe4Uo6Xk0RiVl")
_A_WHSEC = v("whsec", "_", "q8Wm3Zr7Lk1Vx5Tn")

ALDER_FILES = {
    ".env.example": "DATABASE_URL={PGS}user:pass@localhost:5432/billing\nSTRIPE_API_KEY=sk_test_changeme\n"
                    "JWT_SECRET=<generate-me>\n",
    "docker-compose.yml": "services:\n  db:\n    image: postgres:16\n    environment:\n"
                          f"      POSTGRES_PASSWORD: {_A_DEV_DB}\n  api:\n    build: .\n",
    "src/billing/settings.py": "import os\n\nSLACK_BOT_TOKEN = os.environ['SLACK_BOT_TOKEN']\n"
                               f"WEBHOOK_SIGNING_SECRET = \"{_A_WHSEC}\"\n",
    ".github/workflows/deploy.yml": "name: deploy\non: [push]\njobs:\n  ship:\n    runs-on: ubuntu-latest\n"
                                    "    env:\n"
                                    f"      AWS_ACCESS_KEY_ID: {_A_AWS_ID}\n"
                                    f"      AWS_SECRET_ACCESS_KEY: {_A_AWS_SECRET}\n"
                                    "      REGISTRY_TOKEN: ${{ secrets.REGISTRY_TOKEN }}\n    steps:\n      - run: ./ship.sh\n",
    "k8s/prod/secret.yaml": "apiVersion: v1\nkind: Secret\nmetadata:\n  name: billing\ndata:\n"
                            f"  STRIPE_API_KEY: {b64(_A_STRIPE)}\n  JWT_SECRET: {b64(_A_JWT)}\n",
    "k8s/staging/secret.yaml": "apiVersion: v1\nkind: Secret\nmetadata:\n  name: billing\ndata:\n"
                               f"  STRIPE_API_KEY: {b64(_A_STRIPE_TEST)}\n",
}

ALDER = {
    "id": "alder",
    "name": "Alder Payments",
    "tagline": "Billing API on Kubernetes; one deploy pipeline; wants a clean move to a secrets manager",
    "files": ALDER_FILES,
    "tracked": list(ALDER_FILES),
    "owners": [["src/billing/", "payments"], ["k8s/", "platform"], [".github/", "platform"],
               ["docker-compose", "platform"], [".env", "payments"]],
    "history": [
        {"sha": "a1b2c3d", "date": "2025-03-11", "path": ".env.production", "action": "add",
         "text": f"DATABASE_URL={PGS}billing:{_A_DB}@db.prod.internal:5432/billing\nSTRIPE_API_KEY={_A_STRIPE}\n"},
        {"sha": "e4f5a6b", "date": "2025-04-02", "path": ".env.production", "action": "remove", "text": ""},
    ],
    "env_dump": {"label": "env:prod-host-1", "env": "prod",
                 "text": f"DATABASE_URL={PGS}billing:{_A_DB}@db.prod.internal:5432/billing\nPORT=8080\n"},
    "notes": [
        {"id": "A1", "date": "2026-11-16", "who": "Dana (platform lead)", "side": "customer",
         "text": ("We want every service to read secrets at start, nothing baked into images. "
                  "The deploy pipeline is the only thing that touches production.")},
        {"id": "A2", "date": "2026-11-16", "who": "Dana (platform lead)", "side": "customer",
         "text": ("Security asked for an audit trail on every read. We also found the docs for Kubernetes injection confusing, "
                  "we had to read three pages to find the operator setup.")},
        {"id": "A3", "date": "2026-11-18", "who": "Sam (SE)", "side": "vendor",
         "text": "I will give the CI identity read access to the payments and platform folders only."},
        {"id": "A4", "date": "2026-11-23", "who": "Lee (payments)", "side": "customer",
         "text": "We rotated nothing yet. It would be great to see the order to rotate in so the pipeline keeps working."},
    ],
    "identity_scope": ["/payments", "/platform"],
    "poc_log": _log(30, [("STRIPE_API_KEY", "/payments", 200, _OK), ("JWT_SECRET", "/payments", 200, _OK),
                         ("AWS_ACCESS_KEY_ID", "/platform", 200, _OK), ("AWS_SECRET_ACCESS_KEY", "/platform", 200, _OK)] * 5),
    "progress": [
        {"team": "platform", "path": "/platform/AWS_ACCESS_KEY_ID", "step": "imported", "date": "2026-11-25"},
        {"team": "platform", "path": "/platform/AWS_ACCESS_KEY_ID", "step": "rotated", "date": "2026-11-27"},
        {"team": "platform", "path": "/platform/AWS_SECRET_ACCESS_KEY", "step": "imported", "date": "2026-11-25"},
        {"team": "platform", "path": "/platform/AWS_SECRET_ACCESS_KEY", "step": "rotated", "date": "2026-11-27"},
        {"team": "payments", "path": "/payments/STRIPE_API_KEY", "step": "imported", "date": "2026-11-26"},
    ],
    "rollout_start": "2026-11-24",
}

# ------------------------------------------------- cinder: pipeline cannot read

_C_DB = v("Qw9", "nV3xL", "7mZk2TpR")
_C_REDIS = v("rd", "-4Nq8", "Zx1Lw6Vc")
_C_GH = v("gh", "p_", "R7tK2mXw9Lq4ZvN8pB3cYd5HfJ6sA1gE0uTo")
_C_API = v("T5nB", "8wLq2Zx", "V7kMr1Pd")
_C_SESSION = v("s3ss", "-Kp9Lw", "2Zx7VnQ4")

CINDER_FILES = {
    ".env.production": f"DATABASE_URL={PGS}ledger:{_C_DB}@db.internal:5432/ledger\nBANK_API_TOKEN={_C_API}\n",
    ".env.staging": f"DATABASE_URL={PGS}ledger:{_C_DB}@db.staging.internal:5432/ledger\nBANK_API_TOKEN={_C_API}\n",
    "docker-compose.yml": f"services:\n  cache:\n    image: redis:7\n    command: redis-server --requirepass {_C_REDIS}\n",
    "app/settings.py": f"SESSION_SECRET = \"{_C_SESSION}\"\nDEBUG = False\n",
    ".github/workflows/release.yml": "name: release\non: [push]\njobs:\n  ship:\n    runs-on: ubuntu-latest\n    env:\n"
                                    f"      DEPLOY_TOKEN: {_C_GH}\n    steps:\n      - run: ./release.sh\n",
}

CINDER = {
    "id": "cinder",
    "name": "Cinder Ledger",
    "tagline": "Double-entry ledger service; the proof of concept pipeline is failing for one team",
    "files": CINDER_FILES,
    "tracked": list(CINDER_FILES),
    "owners": [["app/", "ledger"], [".env", "ledger"], ["docker-compose", "platform"], [".github/", "platform"]],
    "history": [],
    "env_dump": {"label": "env:prod-host-1", "env": "prod",
                 "text": f"DATABASE_URL={PGS}ledger:{_C_DB}@db.internal:5432/ledger\n"},
    "notes": [
        {"id": "C1", "date": "2026-11-16", "who": "Ines (CISO office)", "side": "customer",
         "text": "Least privilege is a hard requirement. The CI identity must only read the platform folder, nothing else."},
        {"id": "C2", "date": "2026-11-17", "who": "Sam (SE)", "side": "vendor",
         "text": "Agreed, I scoped the ci-deploy identity to the platform folder as asked."},
        {"id": "C3", "date": "2026-11-19", "who": "Raj (ledger lead)", "side": "customer",
         "text": ("The ledger pipeline started failing on Tuesday right after we pointed it at the new store. "
                  "We had to roll back by hand, that cost us a release.")},
        {"id": "C4", "date": "2026-11-20", "who": "Raj (ledger lead)", "side": "customer",
         "text": "There is no way to see which identity can read which folder in one place, we wish the access view showed that."},
    ],
    "identity_scope": ["/platform"],
    "poc_log": _log(21, [("DEPLOY_TOKEN", "/platform", 200, _OK), ("REDIS_PASSWORD", "/platform", 200, _OK),
                         ("DATABASE_URL", "/ledger", 403, _DENY), ("BANK_API_TOKEN", "/ledger", 403, _DENY)] * 5),
    "progress": [
        {"team": "platform", "path": "/platform/DEPLOY_TOKEN", "step": "imported", "date": "2026-11-20"},
        {"team": "ledger", "path": "/ledger/BANK_API_TOKEN", "step": "imported", "date": "2026-11-20"},
    ],
    "rollout_start": "2026-11-19",
}

# --------------------------------------------- brightwave: sprawl and drift

_B_DB = v("Xk4", "mT9vN", "2LqZ8wRp")
_B_DB_STG = v("Yn5", "bV7xK", "3MzQ1tLc")
_B_JWT = v("jw", "t-Hq7Lm", "2ZxV9nKr4")
_B_PEM = v("-----BEGIN ", "RSA PRIVATE KEY-----")
_B_GH = v("gh", "p_", "Zt4Nq8LwK2mXv7RbY3cP9dFh6sJ1gAe5uOo0")
_B_SLACK = v("xox", "b-", "2468013579-Qw8Zr3LkV7xTn5Mp")
_B_AWS_ID = v("AKIA", "3MZQ8WLK7TXN2VBR")
_B_AWS_SECRET = v("Lq7Zx2KwN", "9vTb4MpR", "5cYdH1JfA8sGe3Uo6Xk0RiVm")
_B_WH = v("whsec", "_", "Lk9Zx3Wq7Vm1Rt5Nb")
_B_MAIL = v("SG", ".", "k2LqZx7WvN9TbM4p", ".", "R8cYdH1JfA5sGe3Uo6Xk0RiVmQw")

BRIGHT_FILES = {
    ".env.production": f"DATABASE_URL={PGS}metrics:{_B_DB}@db.prod.internal:5432/metrics\nJWT_SECRET={_B_JWT}\n"
                       f"MAILER_API_KEY={_B_MAIL}\n",
    ".env.staging": f"DATABASE_URL={PGS}metrics:{_B_DB_STG}@db.stg.internal:5432/metrics\nJWT_SECRET={_B_JWT}\n",
    "services/web/config.js": f"module.exports = {{\n  slackToken: '{_B_SLACK}',\n  webhookSecret: '{_B_WH}',\n}};\n",
    "services/data/etl.py": f"WAREHOUSE_PASSWORD = \"{_B_DB}\"\nBATCH = 500\n",
    "scripts/seed.sh": f"#!/bin/sh\ncurl -H \"Authorization: Bearer {_B_GH}\" https://git.example/api/seed\n",
    ".github/workflows/deploy.yml": "name: deploy\non: [push]\njobs:\n  ship:\n    runs-on: ubuntu-latest\n    env:\n"
                                    f"      AWS_ACCESS_KEY_ID: {_B_AWS_ID}\n      AWS_SECRET_ACCESS_KEY: {_B_AWS_SECRET}\n"
                                    "    steps:\n      - run: ./ship.sh\n",
    "k8s/prod/secret.yaml": f"apiVersion: v1\nkind: Secret\nmetadata:\n  name: web\ndata:\n  JWT_SECRET: {b64(_B_JWT)}\n",
}

BRIGHTWAVE = {
    "id": "brightwave",
    "name": "Brightwave Analytics",
    "tagline": "Three teams, years of copied credentials; the rollout has stalled for one team",
    "files": BRIGHT_FILES,
    "tracked": [p for p in BRIGHT_FILES if p != ".env.production"],
    "owners": [["services/web/", "web"], ["services/data/", "data"], ["scripts/", "platform"], [".github/", "platform"],
               ["k8s/", "platform"], ["deploy/", "platform"], [".env", "web"]],
    "history": [
        {"sha": "9f8e7d6", "date": "2024-06-02", "path": "deploy/id_rsa", "action": "add",
         "text": f"{_B_PEM}\nMIIEogIBAAKCAQEAz3Lq7ZxWvN9TbM4pR8cY\n-----END RSA PRIVATE KEY-----\n"},
        {"sha": "8e7d6c5", "date": "2024-06-09", "path": "deploy/id_rsa", "action": "remove", "text": ""},
        {"sha": "7d6c5b4", "date": "2026-11-28", "path": "scripts/seed.sh", "action": "add",
         "text": f"#!/bin/sh\ncurl -H \"Authorization: Bearer {_B_GH}\" https://git.example/api/seed\n"},
    ],
    "env_dump": {"label": "env:prod-host-2", "env": "prod",
                 "text": f"JWT_SECRET={_B_JWT}\nMAILER_API_KEY={_B_MAIL}\n"},
    "notes": [
        {"id": "B1", "date": "2026-11-10", "who": "Mo (VP engineering)", "side": "customer",
         "text": ("Three teams share these credentials and nobody knows who owns what. "
                  "The web team wants to go first, the data team is on a release freeze until January.")},
        {"id": "B2", "date": "2026-11-12", "who": "Mo (VP engineering)", "side": "customer",
         "text": "Compliance needs an audit log of every secret change before the quarter ends, and we need SSO for the dashboard."},
        {"id": "B3", "date": "2026-11-17", "who": "Jun (data lead)", "side": "customer",
         "text": "The docs do not explain how to use the manager from a Python batch job, we could not find a tutorial for it."},
        {"id": "B4", "date": "2026-11-24", "who": "Sam (SE)", "side": "vendor",
         "text": "Web and platform imported their folders; data has not started because of the freeze."},
        {"id": "B5", "date": "2026-11-30", "who": "Jun (data lead)", "side": "customer",
         "text": "Someone pasted a token back into a seed script on Friday, we need a check that blocks that in review."},
    ],
    "identity_scope": ["/web", "/data", "/platform"],
    "poc_log": _log(26, [("JWT_SECRET", "/web", 200, _OK), ("AWS_ACCESS_KEY_ID", "/platform", 200, _OK),
                         ("MAILER_API_KEY", "/web", 200, _OK), ("WAREHOUSE_PASSWORD", "/data", 200, _OK)] * 5),
    "progress": [
        {"team": "web", "path": "/web/JWT_SECRET", "step": "imported", "date": "2026-11-18"},
        {"team": "web", "path": "/web/JWT_SECRET", "step": "rotated", "date": "2026-11-19"},
        {"team": "web", "path": "/web/JWT_SECRET", "step": "verified", "date": "2026-11-20"},
        {"team": "web", "path": "/web/MAILER_API_KEY", "step": "imported", "date": "2026-11-18"},
        {"team": "web", "path": "/web/MAILER_API_KEY", "step": "rotated", "date": "2026-11-19"},
        {"team": "web", "path": "/web/MAILER_API_KEY", "step": "verified", "date": "2026-11-20"},
        {"team": "web", "path": "/web/DATABASE_URL", "step": "imported", "date": "2026-11-27"},
        {"team": "web", "path": "/web/DATABASE_URL", "step": "rotated", "date": "2026-11-29"},
        {"team": "platform", "path": "/platform/AWS_ACCESS_KEY_ID", "step": "imported", "date": "2026-11-19"},
        {"team": "platform", "path": "/platform/AWS_SECRET_ACCESS_KEY", "step": "imported", "date": "2026-11-19"},
        {"team": "platform", "path": "/platform/GITHUB_TOKEN", "step": "imported", "date": "2026-11-19"},
    ],
    "rollout_start": "2026-11-17",
}

CUSTOMERS: dict[str, dict[str, Any]] = {c["id"]: c for c in (ALDER, CINDER, BRIGHTWAVE)}


def get_customer(cid: str) -> dict[str, Any]:
    return CUSTOMERS[cid]


def customer_summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "tagline": c["tagline"]}
