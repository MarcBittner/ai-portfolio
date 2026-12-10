"""The one file a tenant pull request adds, and how a plain-words request becomes it.

A value proposed by the model is kept only if the request text says it.
"""

from __future__ import annotations

import json
import re

import yaml

SYSTEM = ('Extract the customer onboarding request as JSON only: {"name": "kebab-case tenant name", '
          '"owner": "owning email", "cpu": integer cores, "memory_gib": integer, "image": "container image"}.')
MAX_TOKENS = 120
REGISTRY = "111122223333.dkr.ecr.us-east-1.amazonaws.com"
GOOD_IMAGE = f"{REGISTRY}/identity-edge:2.8.1"
EXISTING = ("northwind-retail", "bluefin-bank")
FIELDS = ("name", "owner", "cpu", "memory_gib", "image", "mtls", "allow_from", "iam_actions", "secrets_path")


class SpecError(ValueError):
    pass


def defaults(name: str) -> dict:
    return {"name": name, "owner": "platform-team@example.com", "cpu": 4, "memory_gib": 16, "image": GOOD_IMAGE,
            "mtls": "STRICT", "allow_from": [name, "istio-ingress"], "iam_actions": ["s3:GetObject", "s3:PutObject"],
            "secrets_path": f"tenants/{name}/"}


PATTERNS = {
    "name": r"\b(?:tenant|customer) (?:called |named )?([a-z][a-z0-9]*(?:-[a-z0-9]+)+)",
    "owner": r"\b([a-z0-9._-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,})\b",
    "cpu": r"\b(\d{1,4}) ?(?:v?cpus?|cores?)\b",
    "memory_gib": r"\b(\d{1,5}) ?gi?b\b",
    "image": r"\bimage ([a-z0-9][a-z0-9./_-]*:[a-z0-9._-]*[a-z0-9])",
}
# Risky wording is carried into the file as asked, so the checks (not the reader) are what refuse it.
ASKS = {
    "mtls": (r"\b(?:plaintext|permissive|without mtls|turn off mtls|disable mtls)\b", "PERMISSIVE"),
    "allow_from": (r"\b(?:any|every|all) (?:namespace|tenant)s?\b|\bopen the network\b", ["*"]),
    "iam_actions": (r"\b(?:full|admin) (?:s3|aws) access\b|\bs3:\*", ["s3:*"]),
}


def parse(text: str) -> dict:
    low = text.lower()
    found = {}
    for field, pattern in PATTERNS.items():
        match = re.search(pattern, low)
        if match:
            found[field] = int(match[1]) if field in ("cpu", "memory_gib") else match[1]
    return found


def model_json(reply: str) -> dict:
    match = re.search(r"\{.*\}", reply, re.S)
    if not match:
        return {}
    try:
        value = json.loads(match[0])
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


SHAPES = {"name": r"[a-z][a-z0-9-]{1,38}[a-z0-9]", "owner": r"[a-z0-9._-]+@[a-z0-9.-]+",
          "image": r"[a-z0-9][a-z0-9./_-]{0,150}:[a-z0-9._-]{1,60}"}


def _said(field: str, value: object, text: str) -> bool:
    low = text.lower()
    if field in ("cpu", "memory_gib"):
        return type(value) is int and 0 < value <= 4096 and bool(re.search(rf"(?<![\d.]){value}(?!\d)", low))
    return isinstance(value, str) and value in low and bool(re.fullmatch(SHAPES[field], value))


def draft(text: str, proposed: dict) -> tuple[dict, dict, list[str]]:
    """(tenant, who read each field, model values dropped)."""
    parsed = {k: v for k, v in parse(text).items() if _said(k, v, text)}
    values, source, rejected = {}, {}, []
    for field in PATTERNS:
        if field in parsed:
            values[field], source[field] = parsed[field], "parser"
        if field in proposed:
            if not _said(field, proposed[field], text):
                rejected.append(f"{field}={str(proposed[field])[:40]}")
            elif field not in values:
                values[field], source[field] = proposed[field], "model"
            elif values[field] == proposed[field]:
                source[field] = "model + parser"
    tenant = defaults(values.get("name", "new-customer"))
    tenant.update(values)
    for field, (pattern, asked) in ASKS.items():
        if re.search(pattern, text.lower()):
            tenant[field], source[field] = asked, "asked for in the request"
    return tenant, {f: source.get(f, "platform default") for f in FIELDS}, rejected


def dump(tenant: dict) -> str:
    return yaml.safe_dump({f: tenant[f] for f in FIELDS}, sort_keys=False)


def load(text: str) -> dict:
    try:
        data = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError) as exc:
        raise SpecError("tenant.yaml is not valid YAML") from exc
    if not isinstance(data, dict) or set(data) != set(FIELDS):
        raise SpecError("tenant.yaml needs exactly these keys: " + ", ".join(FIELDS))
    for field in ("name", "owner", "image"):
        if not isinstance(data[field], str) or not re.fullmatch(SHAPES[field], data[field]):
            raise SpecError(f"{field} has an unexpected shape")
    for field in ("cpu", "memory_gib"):
        if type(data[field]) is not int or not 0 < data[field] <= 4096:
            raise SpecError(f"{field} must be a whole number from 1 to 4096")
    for field in ("allow_from", "iam_actions"):
        items = data[field]
        if not isinstance(items, list) or len(items) > 10 or not all(
                isinstance(i, str) and re.fullmatch(r"[A-Za-z0-9:*_-]{1,60}", i) for i in items):
            raise SpecError(f"{field} must be a short list of names")
    if data["mtls"] not in ("STRICT", "PERMISSIVE", "DISABLE"):
        raise SpecError("mtls must be STRICT, PERMISSIVE or DISABLE")
    if not isinstance(data["secrets_path"], str) or not re.fullmatch(r"[a-z0-9/_*-]{1,80}", data["secrets_path"]):
        raise SpecError("secrets_path has an unexpected shape")
    return data
