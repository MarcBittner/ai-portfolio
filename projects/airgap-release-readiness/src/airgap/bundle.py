"""The offline bundle: what is carried across the air gap. Signed with a real Ed25519 key, verified with no network."""

from __future__ import annotations

import copy
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

# Demo key derived from a public string so bundles are reproducible. A real release key lives in an HSM.
_KEY = Ed25519PrivateKey.from_private_bytes(hashlib.sha256(b"demo release key").digest())
PUBLIC_KEY = _KEY.public_key()

IMAGES = ("platform-api", "policy-decision", "key-access", "authz-sidecar", "db-migrator")


def digest(name: str, release: str) -> str:
    return "sha256:" + hashlib.sha256(f"{name}@{release}".encode()).hexdigest()


def canonical(manifest: dict) -> bytes:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()


def sign(manifest: dict) -> str:
    return _KEY.sign(canonical(manifest)).hex()


def verify(manifest: dict, signature: str) -> bool:
    try:
        PUBLIC_KEY.verify(bytes.fromhex(signature), canonical(manifest))
    except (InvalidSignature, ValueError):
        return False
    return True


# k8s: supported minor versions of 1.x. upgrade_from: releases with a tested direct upgrade.
RELEASES: dict[str, dict] = {
    "2.4": {"k8s": [27, 30], "upgrade_from": ["2.2", "2.3"], "idps": ["keycloak", "okta"], "run_as_user": None,
            "ingress_class": "from-values", "external_urls": [], "sbom": list(IMAGES), "bundled": list(IMAGES)},
    "2.5": {"k8s": [28, 31], "upgrade_from": ["2.4"], "idps": ["keycloak", "okta", "entra-id"], "run_as_user": 1000,
            "ingress_class": "nginx", "external_urls": ["https://charts.example.org/common"], "sbom": [i for i in IMAGES if i != "authz-sidecar"],
            "bundled": [i for i in IMAGES if i != "db-migrator"]},
    "2.5.1": {"k8s": [28, 31], "upgrade_from": ["2.4", "2.5"], "idps": ["keycloak", "okta", "entra-id", "adfs-saml"], "run_as_user": None,
              "ingress_class": "from-values", "external_urls": [], "sbom": list(IMAGES), "bundled": list(IMAGES)},
}


def build(release: str) -> dict:
    spec = RELEASES[release]
    manifest = {
        "release": release,
        "chart_images": {n: digest(n, release) for n in IMAGES},
        "bundled_images": {n: digest(n, release) for n in spec["bundled"]},
        "sbom": spec["sbom"],
        **{k: copy.deepcopy(spec[k]) for k in ("k8s", "upgrade_from", "idps", "run_as_user", "ingress_class", "external_urls")},
    }
    return {"manifest": manifest, "signature": sign(manifest)}
