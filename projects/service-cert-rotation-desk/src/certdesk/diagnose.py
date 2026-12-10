"""On-call triage: the model proposes a cause for a TLS error, code accepts it only if the certificates agree."""
from __future__ import annotations

import re

from certdesk import llm, rotate, scan
from certdesk.estate import Estate

CAUSES = {
    "expired": "The server certificate has expired. Rotate it now.",
    "revoked": "The server certificate is revoked. Issue a new key and certificate.",
    "unknown_issuer": "The client does not trust the issuing CA. Publish the trust bundle before rotating servers.",
    "hostname_mismatch": "The client dialled a name that is not in the certificate. Fix the client address or the SAN list.",
    "not_certificate": "The certificate checks out. Look at the network path, not PKI.",
}

LOGS = {
    "expired": "parser -> entity-graph: remote error: tls: failed to verify certificate: x509: certificate has expired or is not yet valid",
    "revoked": "web-edge -> analyst-notes: SSL routines: certificate verify failed: certificate revoked",
    "hostname": "billing -> customer-vault: x509: certificate is valid for customer-vault.svc.internal, not vault.prod.internal",
    "red-herring": "web-edge -> search-api: context deadline exceeded while awaiting headers (TLS handshake timeout)",
    "misleading": "web-edge -> alerting: upstream reset. retry logic assumes the certificate expired, rotating",
}


def target(estate: Estate, log: str) -> str | None:
    names = [n for n in estate.services if re.search(rf"->\s*{re.escape(n)}\b", log)]
    return names[0] if names else None


def rule_cause(log: str) -> str:
    low = log.lower()
    if "revoked" in low:
        return "revoked"
    if "unknown authority" in low or "local issuer" in low:
        return "unknown_issuer"
    if "valid for" in low or "hostname mismatch" in low:
        return "hostname_mismatch"
    if "expired" in low:
        return "expired"
    return "not_certificate"


def evidence(estate: Estate, name: str, log: str) -> dict:
    svc = estate.services[name]
    codes = {f["code"] for f in scan.findings(svc)}
    shake = rotate.probe(estate, svc)
    dialled = re.search(r"not ([a-z0-9.-]+\.internal)", log)
    return {"service": name, "days_left": scan.days_left(svc.cert), "issuer": svc.issuer.name, "revoked": "revoked" in codes,
            "expired": "expired" in codes, "handshake": shake, "dialled": dialled.group(1) if dialled else None, "san": svc.host}


def supported(cause: str, ev: dict) -> bool:
    mismatch = bool(ev["dialled"]) and ev["dialled"] != ev["san"]
    untrusted = "trust bundle has no" in ev["handshake"]["detail"]
    if cause == "expired":
        return ev["expired"]
    if cause == "revoked":
        return ev["revoked"]
    if cause == "unknown_issuer":
        return untrusted
    if cause == "hostname_mismatch":
        return mismatch
    return not (ev["expired"] or ev["revoked"] or untrusted or mismatch)


def verified_cause(ev: dict) -> str:
    return next(c for c in CAUSES if supported(c, ev))


def diagnose(estate: Estate, log: str, visitor: str = "") -> dict:
    name = target(estate, log)
    if not name:
        return {"error": "no known service after '->' in that line"}
    ev = evidence(estate, name, log)
    reply = llm.ask(
        'You triage TLS errors. Reply with JSON only: {"cause": one of ' + ", ".join(CAUSES) + ', "why": one short sentence}.',
        f"Log line: {log[:300]}", visitor, 120)
    data = reply["data"] or {}
    proposed = data.get("cause") if data.get("cause") in CAUSES else None
    source = "model" if proposed else "log-text rules"
    proposed = proposed or rule_cause(log)
    accepted = supported(proposed, ev)
    cause = proposed if accepted else verified_cause(ev)
    return {"service": name, "proposed": proposed, "proposed_by": source, "model_note": str(data.get("why", ""))[:300],
            "accepted": accepted, "cause": cause, "action": CAUSES[cause], "evidence": ev,
            "model": {"tier": reply["tier"], "label": reply["label"]}}
