"""An offline site: a signed license and signed language packs, checked by the C++ library."""

import hashlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from . import binding

# Fixed demo keys. They protect nothing.
VENDOR = Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
STRANGER = Ed25519PrivateKey.from_private_bytes(bytes(range(32, 64)))
PUBLIC = VENDOR.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

DEVICE = "handheld-07"
TODAY = 100
INSTALLED_PACK = 12

LICENSE_CASES = {
    "valid": "License issued for this device",
    "edited": "Someone edits the file to add ten years",
    "copied": "License copied from another handheld",
    "expired": "Used after the expiry day",
    "rollback": "Device clock set back to beat expiry",
}
PACK_CASES = {
    "valid": "Signed German pack v13",
    "altered": "Pack damaged in transit",
    "stranger": "Signed with a key that is not the vendor's",
    "older": "Older pack v11 (downgrade)",
}


def check_license(case: str) -> dict:
    device = "handheld-99" if case == "copied" else DEVICE
    text = f"device={device}\nexpires_day=465\n".encode()
    signature = VENDOR.sign(text)
    if case == "edited":
        text = text.replace(b"465", b"4115")
    today = {"expired": 500, "rollback": 90}.get(case, TODAY)
    status = binding.trust.evsdk_license_check(
        text, len(text), signature, PUBLIC, DEVICE.encode(), today, TODAY)
    return {"status": binding.status_name(status), "file": text.decode(), "today": today}


def check_pack(case: str) -> dict:
    version = 11 if case == "older" else 13
    payload = f"language pack de-DE v{version}".encode()
    manifest = f"version={version}\nsha256={hashlib.sha256(payload).hexdigest()}\n".encode()
    signature = (STRANGER if case == "stranger" else VENDOR).sign(manifest)
    if case == "altered":
        payload += b"\x00"
    status = binding.trust.evsdk_pack_check(
        manifest, len(manifest), signature, PUBLIC, payload, len(payload), INSTALLED_PACK)
    installed = version if status == 0 else INSTALLED_PACK
    return {"status": binding.status_name(status), "installed_after": installed}
