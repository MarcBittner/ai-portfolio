"""Builds real OCI image bytes (layers, config, manifest, multi-arch index) without a daemon."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import tarfile
from dataclasses import dataclass

ARCHES = ("amd64", "arm64")
EPOCH = 1_700_000_000  # SOURCE_DATE_EPOCH


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Layer:
    instruction: str
    files: dict[str, bytes]


def layer_blob(files: dict[str, bytes], mtime: int, order: list[str]) -> tuple[bytes, str]:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in order:
            info = tarfile.TarInfo(name)
            info.size, info.mtime = len(files[name]), mtime
            tar.addfile(info, io.BytesIO(files[name]))
    tar_bytes = raw.getvalue()
    # gzip writes the wall clock into its header unless mtime is given
    return gzip.compress(tar_bytes, mtime=mtime), digest(tar_bytes)


@dataclass
class Image:
    index_digest: str
    manifests: dict[str, str]  # arch -> manifest digest
    layers: dict[str, list[dict]]  # arch -> [{instruction, digest, diff_id, size, files}]
    blobs: dict[str, bytes]


def build(layers: list[Layer], *, pinned: bool = True, clock: int = EPOCH) -> Image:
    """pinned=False reproduces the usual mistakes: wall-clock mtimes and directory order."""
    blobs: dict[str, bytes] = {}
    manifests: dict[str, str] = {}
    described: dict[str, list[dict]] = {}
    entries = []

    def put(data: bytes) -> str:
        blobs[digest(data)] = data
        return digest(data)

    for arch in ARCHES:
        descs, diff_ids, info = [], [], []
        for layer in layers:
            files = {n: b.replace(b"{arch}", arch.encode()) for n, b in layer.files.items()}
            order = sorted(files)
            if not pinned and clock % 2:
                order.reverse()
            blob, diff_id = layer_blob(files, EPOCH if pinned else clock, order)
            d = put(blob)
            diff_ids.append(diff_id)
            descs.append({"mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
                          "digest": d, "size": len(blob)})
            info.append({"instruction": layer.instruction, "digest": d, "diff_id": diff_id,
                         "size": len(blob), "files": sorted(files)})
        config = canonical({"architecture": arch, "os": "linux",
                            "config": {"User": "10001", "Entrypoint": ["/app/engine"]},
                            "rootfs": {"type": "layers", "diff_ids": diff_ids}})
        manifest = canonical({
            "schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {"mediaType": "application/vnd.oci.image.config.v1+json",
                       "digest": put(config), "size": len(config)},
            "layers": descs})
        manifests[arch], described[arch] = put(manifest), info
        entries.append({"mediaType": "application/vnd.oci.image.manifest.v1+json",
                        "digest": manifests[arch], "size": len(manifest),
                        "platform": {"architecture": arch, "os": "linux"}})
    index = canonical({"schemaVersion": 2,
                       "mediaType": "application/vnd.oci.image.index.v1+json",
                       "manifests": entries})
    return Image(put(index), manifests, described, blobs)


def compare(a: Image, b: Image) -> list[dict]:
    """Which instructions produced different bytes, and whether content or metadata differs."""
    out = []
    for arch in ARCHES:
        for x, y in zip(a.layers[arch], b.layers[arch], strict=True):
            if x["digest"] != y["digest"]:
                out.append({"arch": arch, "instruction": x["instruction"],
                            "first": x["digest"], "second": y["digest"],
                            "same_file_list": x["files"] == y["files"]})
    return out
