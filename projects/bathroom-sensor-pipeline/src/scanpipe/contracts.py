"""The upload contract between a seat and the cloud."""

import hashlib
import hmac
import os
import struct
import zlib

_ROOT = os.environ.get("DEVICE_ROOT_KEY", "demo-only-root-key").encode()


class Rejected(ValueError):
    pass


def device_key(device_id: str) -> bytes:
    return hmac.new(_ROOT, device_id.encode(), hashlib.sha256).digest()


def sign(device_id: str, seq: int, sha256: str) -> str:
    return hmac.new(device_key(device_id), f"{device_id}:{seq}:{sha256}".encode(), hashlib.sha256).hexdigest()


def clean_features(raw: dict) -> dict:
    """Field firmware is not tidy: numbers arrive as strings, sometimes with a decimal comma."""
    out = {}
    for name, low, high in (("specific_gravity", 1.0, 1.05), ("blood_index", 0.0, 1.0), ("turbidity", 0.0, 1.0)):
        try:
            value = float(str(raw[name]).replace(",", "."))
        except (KeyError, ValueError) as exc:
            raise Rejected(f"{name} missing or not a number") from exc
        if not low <= value <= high:
            raise Rejected(f"{name} {value} outside {low}-{high}")
        out[name] = round(value, 3)
    out["bowel"] = bool(raw.get("bowel"))
    return out


def scan_image(features: dict, size: int = 24) -> bytes:
    """A synthetic picture so the image path carries real bytes."""
    red = int(40 + 215 * float(str(features["blood_index"]).replace(",", ".")))
    cloud = int(60 + 180 * float(str(features["turbidity"]).replace(",", ".")))
    rows = b"".join(
        b"\x00" + b"".join(bytes((red, 120 + (x * y) % 40, cloud)) for x in range(size)) for y in range(size)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
