"""SPDX SBOM, SLSA-style provenance and an Ed25519 signature over the image index digest."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .build import canonical, sha256

_KEY = Ed25519PrivateKey.generate()  # a new demo key each start; a real pipeline keeps it in a signing service


def sbom(name: str, image: dict) -> dict:
    return {
        "spdxVersion": "SPDX-2.3", "dataLicense": "CC0-1.0", "SPDXID": "SPDXRef-DOCUMENT", "name": name,
        "documentNamespace": f"https://example.invalid/sbom/{name}/{image['digest'].split(':')[1]}",
        "creationInfo": {"created": "2026-01-01T00:00:00Z", "creators": ["Tool: releasegate"]},
        "packages": [{"SPDXID": f"SPDXRef-{p.replace('+', '')}", "name": p, "versionInfo": v,
                      "downloadLocation": "NOASSERTION"} for p, v in sorted(image["packages"].items())],
    }


def provenance(name: str, image: dict, definition_text: str) -> dict:
    return {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": name, "digest": {"sha256": image["digest"].split(":")[1]}}],
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {"buildDefinition": {
            "buildType": "https://example.invalid/releasegate/v1",
            "externalParameters": {"definitionDigest": sha256(definition_text.encode())},
            "resolvedDependencies": [{"name": p, "version": v} for p, v in sorted(image["packages"].items())],
        }},
    }


def sign(digest: str, statement: dict) -> bytes:
    return _KEY.sign(canonical({"digest": digest, "provenance": statement}))


def verify(digest: str, statement: dict, signature: bytes) -> bool:
    try:
        _KEY.public_key().verify(signature, canonical({"digest": digest, "provenance": statement}))
    except InvalidSignature:
        return False
    return True
