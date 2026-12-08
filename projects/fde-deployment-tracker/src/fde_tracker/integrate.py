"""Build an intake configuration from the notes and recorded samples; validate before calling it ready."""
from __future__ import annotations

import copy
import re
from datetime import datetime
from typing import Any

from .extract import NUMBER_RATE, extract_rules

SYNONYMS = {
    "id": {"id", "number", "ticketid", "ticketnumber"},
    "text": {"body", "description", "message", "content", "text"},
    "created_at": {"createdat", "created", "opened", "openedat", "timestamp"},
    "email": {"email", "requesteremail", "contactemail"},
    "priority": {"priority", "urgency", "severity"},
}
REGIONS = {"EU": "eu-west-1", "UK": "uk-south-1", "US": "us-east-1"}


def flatten(d: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in d.items():
        path = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, path + "."))
        else:
            out[path] = v
    return out


def _norm(path: str) -> str:
    return re.sub(r"[^a-z]", "", path.rsplit(".", 1)[-1].lower())


def discover_mapping(samples: list[dict[str, Any]]) -> dict[str, str]:
    flat = [flatten(s) for s in samples]
    paths = {p for f in flat for p in f}
    mapping = {}
    for target, names in SYNONYMS.items():
        cands = [p for p in paths if _norm(p) in names]
        if cands:
            mapping[target] = max(sorted(cands), key=lambda p: sum(p in f for f in flat))
    return mapping


def _tag_items(items: list[dict[str, Any]], tag: str) -> list[dict[str, Any]]:
    return [i for i in items if i["tag"] == tag]


def required_region(items: list[dict[str, Any]]) -> str | None:
    for it in _tag_items(items, "data_residency"):
        m = re.search(r"\b(EU|UK|US)\b", it["quote"])
        if m:
            return REGIONS[m.group(1)]
    return None


def build_artifact(customer: dict[str, Any]) -> dict[str, Any]:
    items = extract_rules(customer["notes"])
    mapping = discover_mapping(customer["samples"])
    rate = 60
    for it in _tag_items(items, "rate_limit"):
        m = NUMBER_RATE.search(it["quote"])
        if m:
            rate = int(m.group(1))
    pii = bool(_tag_items(items, "pii"))
    return {
        "customer": customer["id"],
        "region": required_region(items) or "us-east-1",
        "auth": {"method": "sso_saml" if _tag_items(items, "sso") else "api_key"},
        "network": {"allowlist_required": bool(_tag_items(items, "ip_allowlist"))},
        "rate_limit_per_min": rate,
        "webhook": {"path": "/hooks/intake", "signing_secret_ref": f"vault:{customer['id']}/signing"},
        "mapping": mapping,
        "mask": [mapping["email"]] if pii and "email" in mapping else [],
    }


def _parses(ts: Any) -> bool:
    try:
        datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


STATUS = re.compile(r"\s(\d{3})\s")


def delivery_health(lines: list[str]) -> tuple[float, int]:
    codes = [int(m.group(1)) for line in lines if (m := STATUS.search(line))]
    return (sum(200 <= c < 300 for c in codes) / len(codes) if codes else 0.0, len(codes))


def validate(customer: dict[str, Any], art: dict[str, Any], deliveries: list[str] | None = None) -> dict[str, Any]:
    items = extract_rules(customer["notes"])
    flat = [flatten(s) for s in customer["samples"]]
    checks: list[dict[str, Any]] = []

    def add(check: str, ok: bool, detail: str, sources: list[str] | None = None) -> None:
        checks.append({"check": check, "ok": ok, "detail": detail, "sources": sources or []})

    for target in ("id", "text", "created_at"):
        path = art["mapping"].get(target)
        have = sum(path in f for f in flat) if path else 0
        add(f"mapping.{target}", have == len(flat) and have >= 3,
            f"{path or 'no path'} found in {have}/{len(flat)} recorded samples")
    p = art["mapping"].get("created_at")
    if p:
        bad = sum(not _parses(f.get(p)) for f in flat)
        add("created_at parses", bad == 0, f"{len(flat) - bad}/{len(flat)} timestamps are ISO 8601")
    want_region = required_region(items)
    if want_region:
        src = [i["source"] for i in _tag_items(items, "data_residency")]
        add("region matches requirement", art["region"] == want_region,
            f"config {art['region']}, requirement {want_region}", src)
    sso = _tag_items(items, "sso")
    if sso:
        add("auth matches requirement", art["auth"]["method"] == "sso_saml",
            f"config {art['auth']['method']}, notes ask for SSO", [i["source"] for i in sso])
    pii = _tag_items(items, "pii")
    if pii:
        email = art["mapping"].get("email")
        add("personal data masked", bool(email) and email in art["mask"],
            f"masked paths: {', '.join(art['mask']) or 'none'}", [i["source"] for i in pii])
    ipl = _tag_items(items, "ip_allowlist")
    if ipl:
        add("allowlist declared", art["network"]["allowlist_required"],
            "network.allowlist_required must be true", [i["source"] for i in ipl])
    lines = customer["deliveries"] if deliveries is None else deliveries
    ratio, n = delivery_health(lines)
    add("recorded deliveries succeed", n >= 5 and ratio >= 0.95,
        f"{round(ratio * 100)}% of {n} recorded webhook deliveries returned 2xx (need 95%)")
    return {"checks": checks, "ready": all(c["ok"] for c in checks),
            "failing": [c for c in checks if not c["ok"]]}


def mutate(art: dict[str, Any], how: str) -> dict[str, Any]:
    a = copy.deepcopy(art)
    if how == "drop_mask":
        a["mask"] = []
    elif how == "wrong_region":
        a["region"] = "ap-south-1"
    elif how == "bad_path":
        a["mapping"]["text"] = "no.such.path"
    elif how == "wrong_auth":
        a["auth"]["method"] = "api_key"
    elif how == "bad_time":
        a["mapping"]["created_at"] = a["mapping"].get("email", "x")
    elif how == "no_allowlist":
        a["network"]["allowlist_required"] = False
    return a
