"""Deterministic per-target SDK packages, backend selection and a software bill of materials."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import tarfile

SDK_VERSION = "1.5.0"

TARGETS = {
    "android-arm64-v8a": {"os": "android", "arch": "arm64", "abi": "arm64-v8a", "backends": ["nnapi-npu", "gpu-opencl", "cpu-neon"], "bindings": ["kotlin", "jni", "cpp"]},
    "linux-aarch64": {"os": "linux", "arch": "arm64", "abi": "glibc2.31", "backends": ["npu-rknn", "gpu-vulkan", "cpu-neon"], "bindings": ["cpp", "python"]},
    "linux-x86_64": {"os": "linux", "arch": "x86_64", "abi": "glibc2.31", "backends": ["cpu-avx2"], "bindings": ["cpp", "python"]},
    "container-oci": {"os": "linux", "arch": "multi", "abi": "musl", "backends": ["gpu-vulkan", "cpu-neon", "cpu-avx2"], "bindings": ["python", "rest"]},
}

COMPONENTS = [
    ("speech-enhance", "1.5.0", "Apache-2.0"),
    ("wake-word", "1.5.0", "Apache-2.0"),
    ("asr-streaming", "1.5.0", "Proprietary"),
    ("tts", "1.5.0", "Proprietary"),
    ("onnxruntime", "1.18.1", "MIT"),
    ("llama.cpp", "b3600", "MIT"),
    ("paho-mqtt", "1.6.1", "EPL-2.0"),
    ("open62541", "1.4.2", "MPL-2.0"),
]


def pick_backend(target: str, available: list[str]) -> dict:
    order = TARGETS[target]["backends"]
    for b in order:
        if b in available:
            return {"target": target, "backend": b, "fell_back": b != order[0], "order": order}
    return {"target": target, "backend": None, "fell_back": True, "order": order}


def _blob(label: str, size: int) -> bytes:
    out, i = b"", 0
    while len(out) < size:
        out += hashlib.sha256(f"{label}:{i}".encode()).digest()
        i += 1
    return out[:size]


def build(target: str, perturb: bool = False) -> dict:
    t = TARGETS[target]
    files = {
        f"lib/libedgevoice-{t['arch']}.so": _blob(f"{target}:core", 4096),
        "include/edgevoice/engine.h": _blob("header", 512),
        "manifest.json": json.dumps({"sdk": SDK_VERSION, "target": target, "abi": t["abi"], "backends": t["backends"], "bindings": t["bindings"]}, sort_keys=True).encode(),
    }
    for b in t["backends"]:
        files[f"lib/backend-{b}.so"] = _blob(f"{target}:{b}", 2048)
    if perturb:
        files["BUILDINFO"] = b"built-at: wall-clock embedded by an unpinned build step\n"
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tf:
        for name in sorted(files):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname, ti.mode = len(files[name]), 0, 0, 0, "", "", 0o644
            tf.addfile(ti, io.BytesIO(files[name]))
    gz = io.BytesIO()
    with gzip.GzipFile(fileobj=gz, mode="wb", mtime=0) as g:
        g.write(raw.getvalue())
    data = gz.getvalue()
    return {"target": target, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "files": sorted(files)}


def reproducibility(target: str, perturb: bool) -> dict:
    a = build(target)
    b = build(target, perturb=perturb)
    return {"target": target, "first": a["sha256"], "second": b["sha256"], "identical": a["sha256"] == b["sha256"], "bytes": [a["bytes"], b["bytes"]], "files": [len(a["files"]), len(b["files"])]}


def sbom(target: str) -> dict:
    pkg = build(target)
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "metadata": {"component": {"type": "library", "name": "edgevoice-sdk", "version": SDK_VERSION, "hashes": [{"alg": "SHA-256", "content": pkg["sha256"]}]}, "target": target},
        "components": [{"type": "library", "name": n, "version": v, "licenses": [{"license": {"id": lic}}]} for n, v, lic in COMPONENTS],
    }
