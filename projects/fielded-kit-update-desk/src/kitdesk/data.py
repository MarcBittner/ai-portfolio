"""Invented release and fielded kits."""

import hashlib

VERSION = "4.2.0"
PUBLIC = "docker.io/library"
RELEASE_REGISTRY = "registry.release.example/platform"


def digest(name: str, tag: str) -> str:
    return "sha256:" + hashlib.sha256(f"{name}:{tag}".encode()).hexdigest()


def image(name, tag, size_mb, arches=("amd64", "arm64"), registry=RELEASE_REGISTRY):
    return {"name": name, "tag": tag, "ref": f"{registry}/{name}:{tag}", "size_mb": size_mb,
            "arches": list(arches), "digest": digest(name, tag)}


SERVICES = [
    {"service": "ingest", "port": 8081, "optional": False, "image": image("ingest", "4.2.0", 640)},
    {"service": "track-store", "port": 5432, "optional": False, "image": image("track-store", "4.2.0", 910)},
    {"service": "map-ui", "port": 8080, "optional": False, "image": image("map-ui", "4.2.0", 380)},
    {"service": "video-tiler", "port": 8090, "optional": True,
     "image": image("video-tiler", "4.2.0", 2450, arches=("amd64",))},
    {"service": "cache", "port": 6379, "optional": False, "image": image("redis", "7.4", 140, registry=PUBLIC)},
]

# What earlier releases left on a kit: (name, tag, size on disk in MB)
OLD = [("ingest", "3.8.0", 600), ("track-store", "3.8.0", 880), ("map-ui", "3.8.0", 350),
       ("video-tiler", "3.8.0", 2300)]

KITS = [
    {"id": "MS-02", "name": "Mobile server MS-02", "k8s": "1.29", "arch": "amd64", "installed": "4.0.1",
     "registry": "registry.kit.local:5000", "free_mb": 6200, "media_mb": 16000, "runtime": "k3s ctr",
     "present": [("redis", "7.4")]},
    {"id": "DL-07", "name": "Demo laptop DL-07", "k8s": "1.27", "arch": "arm64", "installed": "4.0.1",
     "registry": "localhost:5000", "free_mb": 9000, "media_mb": 16000, "runtime": "k3s ctr", "present": []},
    {"id": "CC-01", "name": "Customer cluster CC-01", "k8s": "1.30", "arch": "amd64", "installed": "4.1.0",
     "registry": "harbor.enclave.local/platform", "free_mb": 48000, "media_mb": 16000,
     "runtime": "ctr -n k8s.io", "present": [("redis", "7.4"), ("map-ui", "4.2.0")]},
]
