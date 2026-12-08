"""Plain-English request to a service spec, with the sentence each field came from."""

from __future__ import annotations

import re

MAX_TEXT = 4000
EMPTY = {
    "name": "new-service", "runtime": "cloud-run", "ingress": "internal", "publishes": [], "subscribes": [],
    "dlq": False, "max_delivery_attempts": None, "datastore": None, "secrets_in_env": False, "secrets": [],
    "data_class": "internal", "slo_target": None, "synthetic_check": False, "audit_logs": False,
    "retention_years": None, "sa_roles": [], "team": None, "cost_center": None, "envs": [],
    "signed_webhook": False,
}


class IntakeError(ValueError):
    pass


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def extract(text: str) -> tuple[dict, dict]:
    text = " ".join(text.split())
    if not text:
        raise IntakeError("write a request first")
    if len(text) > MAX_TEXT:
        raise IntakeError("request too long")
    spec = {k: (list(v) if isinstance(v, list) else v) for k, v in EMPTY.items()}
    ev: dict[str, str] = {}
    sents = _sentences(text)

    def find(field: str, pattern: str, flags=re.I):
        for s in sents:
            m = re.search(pattern, s, flags)
            if m:
                ev.setdefault(field, s)
                return m
        return None

    if m := find("name", r"(?:called|named)\s+([a-z][a-z0-9-]{1,40})"):
        spec["name"] = m.group(1).lower()
    if find("runtime", r"\b(gke|kubernetes)\b"):
        spec["runtime"] = "gke"
    elif find("runtime", r"cloud run"):
        spec["runtime"] = "cloud-run"
    if find("ingress", r"internal(?:\s+only|\s+ingress)"):
        spec["ingress"] = "internal"
    elif find("ingress", r"\b(public|internet|external)\b"):
        spec["ingress"] = "public"
    if find("signed_webhook", r"\b(signature|signed|hmac)\b"):
        spec["signed_webhook"] = True
    if m := find("subscribes", r"subscrib\w*\s+to\s+(?:the\s+)?(?:topic\s+)?([a-z][a-z0-9-]+)"):
        spec["subscribes"] = [m.group(1).lower()]
    if m := find("publishes", r"publish\w*[^.]*?\bto\s+(?:the\s+)?(?:topic\s+)?([a-z][a-z0-9-]+)"):
        spec["publishes"] = [m.group(1).lower()]
    if find("dlq", r"dead[- ]letter|\bdlq\b"):
        spec["dlq"] = True
        if m := re.search(r"(\d+)\s+(?:delivery\s+)?attempts", text, re.I):
            spec["max_delivery_attempts"] = int(m.group(1))
    if find("datastore", r"cloud sql|postgres"):
        spec["datastore"] = "cloudsql"
    elif find("datastore", r"bigquery"):
        spec["datastore"] = "bigquery"
    elif find("datastore", r"firestore"):
        spec["datastore"] = "firestore"
    if m := find("secrets", r"secret manager\s*\(([a-z0-9-]+)\)"):
        spec["secrets"] = [m.group(1).lower()]
    elif m := find("secrets", r"(?:reads|uses)\s+the\s+([a-z][a-z -]{2,30}?)\s+from an? (?:environment variable|env var)"):
        spec["secrets"] = [m.group(1).strip().replace(" ", "-").lower()]
        spec["secrets_in_env"] = True
    if find("data_class", r"\b(financial|money|payout|card|ledger|bank|transfer|ach)\b"):
        spec["data_class"] = "financial"
    if m := find("slo_target", r"(?:availability|slo|uptime)[^.%]*?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*(?:availability|uptime)"):
        spec["slo_target"] = float(m.group(1) or m.group(2))
    if find("synthetic_check", r"synthetic"):
        spec["synthetic_check"] = True
    if find("audit_logs", r"audit log"):
        spec["audit_logs"] = True
    if m := find("retention_years", r"(\d+)\s*years?"):
        spec["retention_years"] = int(m.group(1))
    if find("sa_roles", r"\b(editor|owner)\s+role"):
        spec["sa_roles"] = ["roles/" + re.search(r"\b(editor|owner)\s+role", text, re.I).group(1).lower()]
    if m := find("team", r"\bteam\s+([a-z][a-z0-9-]+)"):
        spec["team"] = m.group(1).lower()
    if m := find("cost_center", r"cost center\s+([a-z0-9-]+)"):
        spec["cost_center"] = m.group(1).lower()
    low = text.lower()
    envs = [e for e, pat in (("staging", r"\bstaging\b"), ("prod", r"\bprod(?:uction)?\b")) if re.search(pat, low)]
    if envs:
        spec["envs"] = envs
        ev["envs"] = next(s for s in sents if re.search(r"\bstaging\b|\bprod", s, re.I))
    return spec, ev
