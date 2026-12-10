"""The security report: claims derived from evidence, signed, and checkable by the partner."""

from __future__ import annotations

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from . import release as rel

# A fresh key per process: this is a demo. A real release key lives in the vendor's KMS and its public half ships out of band.
_KEY = Ed25519PrivateKey.generate()

CLAIMS = {
    "data-stays": "No partner data leaves the environment beyond what the agreement allows.",
    "partner-keys": "The partner holds the encryption key.",
    "authentic-software": "The software installed is exactly what was released.",
    "no-vendor-access": "The vendor has no standing access.",
    "no-phone-home": "Nothing is reported back to the vendor.",
}

_VENDOR_HOSTS = {rel.VENDOR_TELEMETRY, rel.VENDOR_LICENSE, rel.VENDOR_SUPPORT}


def public_key() -> str:
    raw = _KEY.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return base64.b64encode(raw).decode()


def derive_claims(evidence: list[dict]) -> list[dict]:
    """A claim holds only if its evidence is present and says so. Missing evidence means it does not hold."""
    by = {}
    for e in evidence:
        by.setdefault(e["kind"], []).append(e)

    def claim(cid, rows, ok):
        return {"id": cid, "statement": CLAIMS[cid], "holds": bool(rows) and all(ok(r["data"]) for r in rows), "evidence": [r["id"] for r in rows]}

    conns, probe = by.get("connection", []), by.get("egress-probe", [])
    stays = claim("data-stays", conns + probe, lambda d: d.get("reached") is False if "reached" in d else d["allowed"] and (d["inside"] or d["carries"] in d["agreed"]))
    stays["holds"] = stays["holds"] and bool(probe) and bool(conns)
    phone = claim("no-phone-home", by.get("telemetry", []) + conns, lambda d: d.get("telemetry") is False if "telemetry" in d else d["to"] not in _VENDOR_HOSTS)
    phone["holds"] = phone["holds"] and bool(by.get("telemetry"))
    return [
        stays,
        claim("partner-keys", by.get("key", []), lambda d: d["owner"] == "partner"),
        claim("authentic-software", by.get("digest", []), lambda d: d["received"] == d["released"] == rel.manifest().get(d["artifact"])),
        claim("no-vendor-access", by.get("access", []), lambda d: d["vendor_access"] == "none"),
        phone,
    ]


def _canonical(body: dict) -> bytes:
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def build(partner: str, evidence: list[dict]) -> dict:
    body = {"partner": partner, "release": rel.VERSION, "claims": derive_claims(evidence), "evidence": evidence}
    return {"body": body, "signature": base64.b64encode(_KEY.sign(_canonical(body))).decode()}


def verify(report: dict, key_b64: str) -> dict:
    steps = []
    try:
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(key_b64, validate=True))
        key.verify(base64.b64decode(report["signature"], validate=True), _canonical(report["body"]))
        steps.append({"step": "signature", "ok": True, "detail": "The report is exactly what the release key signed."})
    except (InvalidSignature, ValueError, KeyError, TypeError):
        steps.append({"step": "signature", "ok": False, "detail": "Signature does not match: the report was changed, or signed by someone else."})
    try:
        body = report["body"]
        fresh = derive_claims(body["evidence"])
        same = fresh == body["claims"]
        steps.append({"step": "claims", "ok": same, "detail": "Every claim re-derived from the evidence gives the same answer." if same else "The claims do not follow from the evidence."})
        held = sum(c["holds"] for c in fresh)
        steps.append({"step": "result", "ok": held == len(CLAIMS), "detail": f"{held} of {len(CLAIMS)} claims hold on this evidence."})
    except (KeyError, TypeError, AttributeError):
        steps.append({"step": "claims", "ok": False, "detail": "The report is not readable."})
    return {"valid": all(s["ok"] for s in steps), "steps": steps}


def tamper(report: dict, how: str) -> dict:
    copy = json.loads(json.dumps(report))
    ev = copy["body"]["evidence"]
    if how == "add-connection":
        ev.append({"id": f"E{len(ev) + 1}", "kind": "connection", "text": "job-worker sent compound structures out.",
                   "data": {"from": "job-worker", "to": "collector.example", "carries": "compound-structures", "inside": False, "allowed": False, "agreed": []}})
    elif how == "hide-evidence":
        copy["body"]["evidence"] = [e for e in ev if e["kind"] != "egress-probe"]
    elif how == "resign":
        ev[0]["data"]["approver"] = "someone else"
        copy["signature"] = base64.b64encode(Ed25519PrivateKey.generate().sign(_canonical(copy["body"]))).decode()
    else:
        raise ValueError("unknown change")
    return copy
