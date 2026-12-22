import hashlib
import io
import json

import numpy as np


class PreconditionFailed(Exception):
    pass


class ObjectStore:
    """In-memory object store with S3-style conditional writes (If-Match / If-None-Match)."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def etag(self, key: str) -> str | None:
        body = self.objects.get(key)
        return None if body is None else hashlib.sha256(body).hexdigest()

    def put(self, key: str, body: bytes, if_match: str | None = None) -> str:
        if if_match is not None and self.etag(key) != (None if if_match == "*" else if_match):
            raise PreconditionFailed(key)
        self.objects[key] = body
        return self.etag(key)

    def get(self, key: str) -> bytes:
        return self.objects[key]


def save_checkpoint(store: ObjectStore, step: int, params: list[np.ndarray]) -> str:
    """Write the blob first and the manifest last, so a half-written checkpoint is never listed."""
    buf = io.BytesIO()
    np.savez(buf, *params)
    key = f"ckpt/{step:05d}.npz"
    digest = store.put(key, buf.getvalue())
    tag = store.etag("ckpt/manifest.json") or "*"
    entries = json.loads(store.get("ckpt/manifest.json")) if tag != "*" else []
    entries = [e for e in entries if e["step"] < step] + [{"step": step, "key": key, "sha256": digest}]
    store.put("ckpt/manifest.json", json.dumps(entries[-5:]).encode(), if_match=tag)
    return key


def load_latest(store: ObjectStore) -> tuple[int, list[np.ndarray], list[int]]:
    """Newest checkpoint whose checksum still matches, plus the steps rejected on the way."""
    rejected: list[int] = []
    for entry in reversed(json.loads(store.get("ckpt/manifest.json"))):
        if store.etag(entry["key"]) != entry["sha256"]:
            rejected.append(entry["step"])
            continue
        data = np.load(io.BytesIO(store.get(entry["key"])))
        return entry["step"], [data[f"arr_{i}"] for i in range(len(data.files))], rejected
    raise LookupError("no intact checkpoint")
