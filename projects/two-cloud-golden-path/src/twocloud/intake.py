"""Plain-English request to a service spec, with the sentence each field came from."""

from __future__ import annotations

import re

MAX_TEXT = 4000
EMPTY = {
    "name": "new-service", "clouds": ["gcp"], "runtime": "serverless", "ingress": "internal", "subscribes": [],
    "dlq": False, "max_delivery_attempts": None, "database": False, "secrets_in_env": False, "secrets": [],
    "data_class": "internal", "slo_target": None, "audit_logs": False, "retention_years": None, "broad_role": False,
    "team": None, "cost_center": None, "envs": [],
}


class IntakeError(ValueError):
    pass


def extract(text: str) -> tuple[dict, dict]:
    text = " ".join(text.split())
    if not text:
        raise IntakeError("write a request first")
    if len(text) > MAX_TEXT:
        raise IntakeError("request too long")
    spec = {k: (list(v) if isinstance(v, list) else v) for k, v in EMPTY.items()}
    ev: dict[str, str] = {}
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]

    def find(field: str, pattern: str):
        for s in sents:
            m = re.search(pattern, s, re.I)
            if m:
                ev.setdefault(field, s)
                return m
        return None

    if m := find("name", r"(?:called|named)\s+([a-z][a-z0-9-]{1,40})"):
        spec["name"] = m.group(1).lower().rstrip("-")
    gcp = find("clouds", r"\b(gcp|google cloud|cloud run|gke)\b")
    aws = find("clouds", r"\b(aws|amazon|fargate|ecs|eks)\b")
    if gcp or aws:
        spec["clouds"] = [c for c, hit in (("gcp", gcp), ("aws", aws)) if hit]
    if find("runtime", r"\b(gke|eks|kubernetes|virtual machine|ec2)\b"):
        spec["runtime"] = "kubernetes"
    if find("ingress", r"internal(?:\s+only|\s+ingress)"):
        spec["ingress"] = "internal"
    elif find("ingress", r"\b(public|internet|external)\b"):
        spec["ingress"] = "public"
    if m := find("subscribes", r"subscrib\w*\s+to\s+(?:the\s+)?(?:queue\s+|topic\s+)?([a-z][a-z0-9-]+)"):
        spec["subscribes"] = [m.group(1).lower()]
    if find("dlq", r"dead[- ]letter|\bdlq\b"):
        spec["dlq"] = True
        if m := re.search(r"(\d+)\s+(?:delivery\s+)?attempts", text, re.I):
            spec["max_delivery_attempts"] = int(m.group(1))
    if find("database", r"postgres|cloud sql|\brds\b|database"):
        spec["database"] = True
    if m := find("secrets", r"secret (?:store|manager)\s*\(([a-z0-9-]+)\)"):
        spec["secrets"] = [m.group(1).lower()]
    elif m := find("secrets", r"(?:reads|uses)\s+the\s+([a-z][a-z -]{2,30}?)\s+from an? (?:environment variable|env var)"):
        spec["secrets"] = [m.group(1).strip().replace(" ", "-").lower()]
        spec["secrets_in_env"] = True
    if find("data_class", r"\b(transcripts?|health|caller|patient|veteran|phi|hipaa|crisis)\b"):
        spec["data_class"] = "sensitive"
    if m := find("slo_target", r"(?:availability|slo|uptime)[^.%]*?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*(?:availability|uptime)"):
        spec["slo_target"] = float(m.group(1) or m.group(2))
    if find("audit_logs", r"audit log"):
        spec["audit_logs"] = True
    if m := find("retention_years", r"(\d+)\s*years?"):
        spec["retention_years"] = int(m.group(1))
    if find("broad_role", r"\b(admin|administrator|editor|owner)\s+(?:role|access)"):
        spec["broad_role"] = True
    if m := find("team", r"\bteam\s+([a-z][a-z0-9-]+)"):
        spec["team"] = m.group(1).lower()
    if m := find("cost_center", r"cost center\s+([a-z0-9-]+)"):
        spec["cost_center"] = m.group(1).lower()
    envs = [e for e, pat in (("staging", r"\bstaging\b"), ("prod", r"\bprod(?:uction)?\b")) if find("envs", pat)]
    spec["envs"] = envs
    return spec, ev
