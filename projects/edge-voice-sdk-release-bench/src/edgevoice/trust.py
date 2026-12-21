"""Offline license activation and signed model or language-pack updates (Ed25519)."""
from __future__ import annotations

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _key(seed: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(hashlib.sha256(seed.encode()).digest())


VENDOR = _key("edgevoice-demo-vendor")
ROGUE = _key("edgevoice-demo-rogue")
VENDOR_PUB = VENDOR.public_key()


def public_hex() -> str:
    return VENDOR_PUB.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def _canon(doc: dict) -> bytes:
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


def sign(doc: dict, key: Ed25519PrivateKey = VENDOR) -> dict:
    return {"doc": doc, "sig": base64.b64encode(key.sign(_canon(doc))).decode()}


def verify(signed: dict) -> bool:
    try:
        VENDOR_PUB.verify(base64.b64decode(signed["sig"]), _canon(signed["doc"]))
        return True
    except (InvalidSignature, ValueError, KeyError):
        return False


def activation_request(device_id: str, nonce: str) -> str:
    return base64.urlsafe_b64encode(f"{device_id}|{nonce}".encode()).decode().rstrip("=")


def issue_license(request_code: str, features: list[str], not_after_day: int) -> dict:
    raw = base64.urlsafe_b64decode(request_code + "=" * (-len(request_code) % 4)).decode()
    device_id, nonce = raw.split("|", 1)
    return sign({"type": "license", "device_id": device_id, "nonce": nonce, "features": features, "not_after_day": not_after_day})


def check_license(lic: dict, device_id: str, today: int, last_seen_day: int) -> dict:
    if not verify(lic):
        return {"ok": False, "code": "LICENSE_INVALID", "why": "signature does not verify against the vendor key embedded in the SDK"}
    d = lic["doc"]
    if d["device_id"] != device_id:
        return {"ok": False, "code": "LICENSE_INVALID", "why": f"bound to {d['device_id']}, this device is {device_id}"}
    if today < last_seen_day:
        return {"ok": False, "code": "LICENSE_INVALID", "why": f"clock moved back {last_seen_day - today} days; the device keeps the highest day it has seen"}
    if today > d["not_after_day"]:
        return {"ok": False, "code": "LICENSE_EXPIRED", "why": f"expired {today - d['not_after_day']} days ago"}
    return {"ok": True, "code": "OK", "why": f"valid, {d['not_after_day'] - today} days left", "features": d["features"]}


def make_pack(name: str, kind: str, version: int, payload: bytes, min_sdk: str = "1.4.0") -> dict:
    return {"manifest": sign({"type": "pack", "name": name, "kind": kind, "version": version, "sha256": hashlib.sha256(payload).hexdigest(), "min_sdk": min_sdk}), "payload": base64.b64encode(payload).decode()}


def apply_pack(pack: dict, installed: dict[str, int], sdk: str) -> dict:
    m = pack["manifest"]
    if not verify(m):
        return {"ok": False, "code": "SIGNATURE", "why": "manifest signature does not verify"}
    d = m["doc"]
    payload = base64.b64decode(pack["payload"])
    if hashlib.sha256(payload).hexdigest() != d["sha256"]:
        return {"ok": False, "code": "HASH", "why": "payload does not match the signed hash"}
    if d["version"] <= installed.get(d["name"], 0):
        return {"ok": False, "code": "ROLLBACK", "why": f"version {d['version']} is not newer than installed {installed.get(d['name'], 0)}"}
    if tuple(map(int, d["min_sdk"].split("."))) > tuple(map(int, sdk.split("."))):
        return {"ok": False, "code": "SDK_TOO_OLD", "why": f"needs SDK {d['min_sdk']}, device has {sdk}"}
    return {"ok": True, "code": "OK", "why": f"{d['name']} v{d['version']} installed", "name": d["name"], "version": d["version"]}
