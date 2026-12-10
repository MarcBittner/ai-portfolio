"""Rotation is planned as a Git change, proved with a real handshake, and only then applied."""

from __future__ import annotations

import difflib

import yaml

from certdesk import pki, scan
from certdesk.estate import POLICY, Estate, Service


class Refused(Exception):
    pass


def manifest(svc: Service, issuer: str, lifetime_days: int, automated: bool) -> str:
    doc = {
        "apiVersion": "cert-manager.io/v1",
        "kind": "Certificate",
        "metadata": {"name": svc.name, "namespace": svc.team, "labels": {"data-classification": svc.data}},
        "spec": {
            "secretName": f"{svc.name}-tls",
            "dnsNames": [svc.host],
            "duration": f"{lifetime_days * 24}h",
            "issuerRef": {"name": issuer, "kind": "ClusterIssuer"},
        },
    }
    if automated:
        doc["spec"]["renewBefore"] = f"{max(lifetime_days // 3, 7) * 24}h"
        doc["spec"]["privateKey"] = {"algorithm": "ECDSA", "size": 256, "rotationPolicy": "Always"}
    return yaml.safe_dump(doc, sort_keys=False)


def diff(estate: Estate, svc: Service) -> str:
    current = (svc.cert.not_valid_after_utc - svc.cert.not_valid_before_utc).days
    before = manifest(svc, svc.issuer.name, current, svc.managed == "cert-manager")
    after = manifest(svc, estate.new.name, POLICY[svc.data], True)
    path = f"clusters/prod/certs/{svc.name}.yaml"
    return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), f"a/{path}", f"b/{path}"))


def plan(estate: Estate) -> dict:
    flagged = [r for r in scan.inventory(estate) if r["findings"]]
    urgent = [r["service"] for r in flagged if {f["code"] for f in r["findings"]} & {"revoked", "expired", "expiring"}]
    rest = [r["service"] for r in flagged if r["service"] not in urgent]
    waves = [
        {
            "name": "0. Publish trust bundle",
            "why": f"every client must trust {estate.new.name} before any server presents it",
            "services": [],
            "done": estate.trust_new,
        },
        {"name": "1. Revoked, expired, expiring", "why": "outage or exposure now", "services": urgent, "done": not urgent},
        {"name": "2. Policy and hygiene", "why": "weak keys, long lifetimes, hand renewal, old issuer", "services": rest, "done": not rest},
    ]
    return {"waves": waves, "trust_published": estate.trust_new}


def publish_trust(estate: Estate) -> dict:
    estate.trust_new = True
    return {"trusted": [estate.root.name, estate.old.name, estate.new.name]}


def probe(estate: Estate, svc: Service, cert=None, key=None, issuer: pki.Authority | None = None) -> dict:
    """Clients accept only the issuing CAs in their bundle, as in a private mesh; the new CA is absent until published."""
    issuer = issuer or svc.issuer
    if issuer is estate.new and not estate.trust_new:
        return {"ok": False, "detail": f"client trust bundle has no {issuer.name}: unable to get local issuer certificate"}
    return pki.handshake(cert or svc.cert, key or svc.key, [issuer], [estate.root], svc.host, [issuer])


def rotate(estate: Estate, name: str, approved_by: str) -> dict:
    svc = estate.services[name]
    if not approved_by.strip():
        raise Refused("a rotation needs a named approver")
    steps = []
    lifetime = POLICY[svc.data]
    cert, key = pki.leaf(estate.new, svc.host, lifetime, lifetime)
    steps.append(
        {"step": f"issue {lifetime}-day certificate from {estate.new.name}", "ok": True, "detail": format(cert.serial_number, "x")[:12]}
    )
    test = probe(estate, svc, cert, key, estate.new)
    steps.append({"step": "canary TLS handshake with the clients' current trust bundle", **test})
    if not test["ok"]:
        steps.append(
            {
                "step": "stop: old certificate stays in place",
                "ok": True,
                "detail": "nothing changed" + ("" if estate.trust_new else ". Publish the trust bundle first."),
            }
        )
        return {"applied": False, "steps": steps}
    old = svc.cert
    svc.issuer.revoked.add(old.serial_number)
    svc.cert, svc.key, svc.issuer, svc.managed, svc.compromised = cert, key, estate.new, "cert-manager", False
    steps.append(
        {
            "step": "switch the secret and revoke the old serial",
            "ok": True,
            "detail": f"serial {format(old.serial_number, 'x')[:12]} revoked",
        }
    )
    steps.append({"step": "verify the live endpoint again", **probe(estate, svc)})
    return {"applied": True, "steps": steps}
