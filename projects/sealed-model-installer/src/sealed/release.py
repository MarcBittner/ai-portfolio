"""The release being installed. Artifact contents are synthetic; their digests are computed for real."""

from __future__ import annotations

import hashlib

VERSION = "2027.1"
MODEL_API = "api.frontier-model.example"
VENDOR_TELEMETRY = "telemetry.vendor.example"
VENDOR_LICENSE = "license.vendor.example"
VENDOR_SUPPORT = "support.vendor.example"
PUBLIC_HUB = "weights.public-hub.example"
PUBLIC_REGISTRY = "registry.public.example"

IMAGES = ("inference-api", "job-worker", "notebook-ui", "llm-router")

# engine -> GPU memory in GB
ENGINES = {"admet": 16, "cryptic-pockets": 40, "small-molecules": 24, "nucleic-acids": 24, "degraders": 48}

# task -> what the prompt contains if the task is sent to a model
TASKS = {"literature-summary": "public-text", "assay-summary": "assay-results", "design-rationale": "compound-structures"}


def artifact(name: str) -> bytes:
    return f"{name}@{VERSION}\n".encode() * 64


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest() -> dict[str, str]:
    names = [f"image/{i}" for i in IMAGES] + [f"weights/{e}" for e in ENGINES]
    return {n: digest(artifact(n)) for n in names}
