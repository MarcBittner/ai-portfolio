"""Rules classify an incident log and propose a connector config patch; the model only narrates."""
import re

RULES = [
    ("auth_expired", re.compile(r"\b401\b|unauthori[sz]ed|token (?:expired|invalid)", re.I)),
    ("timeout_no_retry", re.compile(r"read timeout|timed out|timeout after", re.I)),
    ("schema_mismatch", re.compile(r"does not match format|ValueError|unconverted data|invalid (?:date|layout)|unexpected layout(?!.*ERR)", re.I)),
    ("soft_error_200", re.compile(r"body starts with .ERR|soft error|\bERR\d{2}\b.*\b200\b|\b200\b.*\bERR\d{2}\b", re.I | re.S)),
]
ORDER = ["auth_expired", "timeout_no_retry", "soft_error_200", "schema_mismatch"]

PATCHES = {
    "schema_mismatch": ({"date_format": "%d%m%Y"}, "The legacy system sends the date as DDMMYYYY; the connector expected YYYYMMDD. Map the field as DDMMYYYY."),
    "soft_error_200": ({"soft_error_check": True, "retries": 2}, "The legacy system reports errors inside HTTP 200. Treat a body starting with ERRnn as a failure and retry (the batch lock clears)."),
    "timeout_no_retry": ({"timeout_ms": 5000, "retries": 1}, "The legacy call takes about 3.5 s; the timeout is 2 s with no retry. Raise the timeout and allow one retry."),
    "auth_expired": ({"token_refresh": True}, "The service token expired. Enable token refresh on the connector."),
}
RUNBOOK = {
    "schema_mismatch": "Field-level contract mismatch: compare a raw response with the mapping before touching the process model.",
    "soft_error_200": "Never trust status codes from legacy gateways: inspect the body.",
    "timeout_no_retry": "Measure the real latency first; set timeout above p99 and bound retries.",
    "auth_expired": "Check credential lifetime before debugging payloads.",
}


def classify(log_text: str) -> str:
    hits = {k for k, rx in RULES if rx.search(log_text)}
    if "soft_error_200" in hits:
        hits.discard("schema_mismatch")
    for k in ORDER:
        if k in hits:
            return k
    return "unknown"


def propose(kind: str, cfg: dict) -> dict | None:
    if kind not in PATCHES:
        return None
    patch, why = PATCHES[kind]
    patch = {k: v for k, v in patch.items() if cfg.get(k) != v}
    return {"kind": kind, "patch": patch, "why": why, "runbook": RUNBOOK[kind], "before": {k: cfg[k] for k in patch}}
