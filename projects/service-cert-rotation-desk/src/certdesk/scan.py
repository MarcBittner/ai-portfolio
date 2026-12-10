"""Findings come only from what is in the certificate, the issuer's CRL and the policy table."""
from __future__ import annotations

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import rsa

from certdesk import pki
from certdesk.estate import POLICY, RENEW_BEFORE, Estate, Service

SEVERITY = {"revoked": 100, "expired": 95, "chain_broken": 90, "expiring": 70, "weak_key": 50,
            "issuer_expires_first": 40, "lifetime_over_policy": 30, "manual_renewal": 15}
DATA_WEIGHT = {"restricted": 1.5, "confidential": 1.2, "internal": 1.0, "public": 0.8}


def days_left(cert) -> int:
    return (cert.not_valid_after_utc - pki.now()).days


def findings(svc: Service) -> list[dict]:
    cert, issuer, out = svc.cert, svc.issuer, []

    def add(code: str, text: str) -> None:
        out.append({"code": code, "text": text, "severity": SEVERITY[code]})

    left = days_left(cert)
    if cert.serial_number in issuer.revoked:
        add("revoked", f"serial is on the {issuer.name} revocation list but is still deployed")
    try:
        cert.verify_directly_issued_by(issuer.cert)
    except (InvalidSignature, ValueError, TypeError):
        add("chain_broken", f"signature does not verify against {issuer.name}")
    if left < 0:
        add("expired", f"expired {-left} day(s) ago")
    elif left < RENEW_BEFORE:
        add("expiring", f"expires in {left} day(s), inside the {RENEW_BEFORE}-day renewal window")
    key = cert.public_key()
    if isinstance(key, rsa.RSAPublicKey) and key.key_size < 2048:
        add("weak_key", f"RSA {key.key_size} key, below the 2048-bit floor")
    if cert.not_valid_after_utc > issuer.cert.not_valid_after_utc:
        add("issuer_expires_first", f"outlives its issuer: {issuer.name} expires in {days_left(issuer.cert)} day(s)")
    lifetime = (cert.not_valid_after_utc - cert.not_valid_before_utc).days
    if lifetime > POLICY[svc.data]:
        add("lifetime_over_policy", f"{lifetime}-day lifetime, {svc.data} data allows {POLICY[svc.data]}")
    if svc.managed == "manual":
        add("manual_renewal", "renewed by hand, no controller will rotate it")
    return out


def score(svc: Service, found: list[dict]) -> int:
    if not found:
        return 0
    top = max(f["severity"] for f in found)
    return round((top + 3 * (len(found) - 1)) * DATA_WEIGHT[svc.data])


def row(svc: Service) -> dict:
    found = findings(svc)
    return {"service": svc.name, "team": svc.team, "data": svc.data, "issuer": svc.issuer.name, "managed": svc.managed,
            "days_left": days_left(svc.cert), "serial": format(svc.cert.serial_number, "x")[:12], "findings": found,
            "callers": list(svc.callers), "score": score(svc, found)}


def inventory(estate: Estate) -> list[dict]:
    return sorted((row(s) for s in estate.services.values()), key=lambda r: (-r["score"], r["days_left"]))
