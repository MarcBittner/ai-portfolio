"""Internal developer tooling: a new service from a request. The assistant fills the template's inputs; code renders and checks it."""

from __future__ import annotations

import re

LANGS = {"python": ("python:3.11-slim", "pytest -q"), "go": ("golang:1.22", "go test ./..."), "node": ("node:20-slim", "npm test")}
NAME = re.compile(r"^[a-z][a-z0-9-]{2,30}$")
SLO_WORDS = {"checkout": 0.9995, "payments": 0.9995, "orders": 0.999, "batch": 0.99, "reports": 0.99}


def read_request(text: str) -> dict:
    low = text.lower()
    lang = next((k for k in LANGS if k in low), "python")
    name_m = re.search(r"\b(?:called|named)\s+([a-z][a-z0-9-]+)", low)
    name = name_m.group(1) if name_m else re.sub(r"[^a-z0-9]+", "-", low).strip("-")[:24] or "new-service"
    slo = next((v for k, v in SLO_WORDS.items() if k in low), 0.999)
    return {"name": name, "language": lang, "slo": slo, "database": "database" in low or " db" in low or "postgres" in low,
            "wants_admin_access": any(w in low for w in ("admin", "full access", "any permission", "root"))}


def render(spec: dict) -> dict:
    if not NAME.match(spec["name"]):
        raise ValueError("service name must be 3-31 lowercase letters, digits or dashes")
    if spec["language"] not in LANGS:
        raise ValueError("language not on the paved road")
    image, test_cmd = LANGS[spec["language"]]
    n = spec["name"]
    tf = [f'module "{n}" {{', '  source  = "git::https://example.invalid/platform//modules/eks-service?ref=v3.2.0"',
          f'  name    = "{n}"', '  owner   = "team-from-catalog"', '  env     = "prod"']
    if spec["database"]:
        tf.append('  rds     = { engine = "postgres", encrypted = true, backup_days = 14 }')
    tf.append("}")
    ci = ["# generated: same stages as every other service", "stages: [lint, test, plan, policy, canary, verify, promote]",
          f"image: {image}", f"test: {test_cmd}", "state: s3://tfstate/" + n, "deploy: argocd app sync " + n]
    budget = round((1 - spec["slo"]) * 100, 3)
    alert = [f"- alert: {n}-fast-burn", f"  expr: error_ratio_5m > {round(14.4 * (1 - spec['slo']), 5)} and error_ratio_1h > {round(14.4 * (1 - spec['slo']), 5)}",
             "  labels: { severity: page }", f"# SLO {spec['slo'] * 100:g}% leaves an error budget of {budget}%"]
    notes = []
    if spec["wants_admin_access"]:
        notes.append("Admin access was asked for and not granted: the service role gets only the queue, bucket and database it declares.")
    return {"spec": spec, "files": {"main.tf": "\n".join(tf), "pipeline.yaml": "\n".join(ci), "alerts.yaml": "\n".join(alert)}, "notes": notes}
