"""DSSE-signed in-toto provenance over an image digest, and the check run before delivery."""

from __future__ import annotations

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from .oci import canonical, digest

PAYLOAD_TYPE = "application/vnd.in-toto+json"
BUILDER = "ci://release-pipeline/protected-tag"


def new_key() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def public_pem(key) -> str:
    return key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def _pae(payload: bytes) -> bytes:
    kind = PAYLOAD_TYPE.encode()
    return b"DSSEv1 %d %s %d %s" % (len(kind), kind, len(payload), payload)


def attest(key, image_digest: str, version: str, commit: str, materials: dict[str, str],
           builder: str = BUILDER) -> dict:
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": "engine", "digest": {"sha256": image_digest.split(":")[1]}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {"builder": {"id": builder}, "version": version, "commit": commit,
                      "materials": materials},
    }
    payload = canonical(statement)
    sig = key.sign(_pae(payload), ec.ECDSA(hashes.SHA256()))
    return {"payloadType": PAYLOAD_TYPE, "payload": base64.b64encode(payload).decode(),
            "signatures": [{"sig": base64.b64encode(sig).decode()}]}


def verify(pem: str, envelope: dict | None, blobs: dict[str, bytes], pulled: str) -> list[dict]:
    """Admission checks, in order. `pulled` is the index digest the customer site asked for."""
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str) -> bool:
        checks.append({"name": name, "ok": ok, "detail": detail})
        return ok

    if not check("provenance present", envelope is not None, "an unsigned image is refused"):
        return checks
    payload = base64.b64decode(envelope["payload"])
    try:
        serialization.load_pem_public_key(pem.encode()).verify(
            base64.b64decode(envelope["signatures"][0]["sig"]), _pae(payload),
            ec.ECDSA(hashes.SHA256()))
        good = True
    except InvalidSignature:
        good = False
    if not check("signature matches the release key", good, "ECDSA P-256 over the DSSE envelope"):
        return checks
    statement = json.loads(payload)
    signed = "sha256:" + statement["subject"][0]["digest"]["sha256"]
    check("signature is for this image", signed == pulled, f"signed {signed[:19]}")
    builder = statement["predicate"]["builder"]["id"]
    check("built by the release pipeline", builder == BUILDER, builder)
    bad = []
    seen = []

    def walk(d: str) -> None:
        data = blobs.get(d)
        if data is None or digest(data) != d:
            bad.append(d)
            return
        seen.append(d)
        if data[:1] != b"{":
            return
        doc = json.loads(data)
        for child in [*doc.get("manifests", []), *doc.get("layers", [])]:
            walk(child["digest"])
        if "config" in doc and "digest" in doc["config"]:
            walk(doc["config"]["digest"])

    walk(pulled)
    check("every blob hashes to its name", not bad,
          f"mismatch at {bad[0][:19]}" if bad else f"{len(seen)} blobs rehashed")
    return checks
