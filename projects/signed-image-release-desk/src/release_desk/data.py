"""Synthetic product: a fictional scanning engine, its releases and the sites that run it."""

from __future__ import annotations

from .oci import ARCHES, Layer, build, digest

BASE = "registry.example/base/debian-slim@" + digest(b"debian-slim bookworm 2026-11")

GOOD_DOCKERFILE = f"""FROM {BASE}
COPY requirements.lock /app/
RUN pip install --require-hashes -r /app/requirements.lock
COPY engine/ /app/
USER 10001
ENTRYPOINT ["/app/engine"]
"""

BAD_DOCKERFILE = """FROM debian:bookworm-slim
ARG REGISTRY_TOKEN=example-not-a-real-token
RUN apt-get update && apt-get install -y curl
RUN curl -sSL https://tools.example/install.sh | sh
COPY engine/ /app/
RUN pip install -r /app/requirements.txt
ENTRYPOINT ["/app/engine"]
"""

CLEAN_SBOM = {"openssl": "3.0.15", "libxml2": "2.12.9", "requests": "2.32.4", "nmap": "7.95"}
OLD_SBOM = {**CLEAN_SBOM, "openssl": "3.0.11", "requests": "2.31.0"}


def layers(version: str, sbom: dict[str, str]) -> list[Layer]:
    packages = "".join(f"{n}=={v}\n" for n, v in sorted(sbom.items())).encode()
    return [
        Layer("FROM " + BASE[:48] + "...", {"etc/os-release": b"ID=debian\nARCH={arch}\n"}),
        Layer("RUN pip install --require-hashes -r /app/requirements.lock",
              {"app/requirements.lock": packages,
               "usr/lib/site-packages/installed.txt": packages}),
        Layer("COPY engine/ /app/",
              {"app/engine": f"engine {version} {{arch}}\n".encode(),
               "app/modules/discovery.py": b"def discover():\n    return []\n",
               "app/modules/report.py": b"def report():\n    return ''\n"}),
    ]


SCENARIOS = {
    "clean": {"title": "1. Release a bug fix", "dockerfile": GOOD_DOCKERFILE,
              "sbom": CLEAN_SBOM, "pinned": True},
    "drift": {"title": "2. Build that is not reproducible", "dockerfile": GOOD_DOCKERFILE,
              "sbom": CLEAN_SBOM, "pinned": False},
    "unsafe": {"title": "3. Unsafe Dockerfile and an old library", "dockerfile": BAD_DOCKERFILE,
               "sbom": OLD_SBOM, "pinned": True},
}


def seed_registry() -> tuple[list[dict], dict[str, str], dict[str, bytes]]:
    manifests: list[dict] = []
    blobs: dict[str, bytes] = {}
    index: dict[str, str] = {}
    history = [("4.0.0", 210), ("4.1.0", 150), ("4.2.0", 96), ("4.3.0", 55), ("4.4.0", 20),
               ("4.4.1", 6), ("pr-812", 40), ("pr-815", 33), ("pr-901", 3)]
    for tag, age in history:
        image = build(layers(tag, CLEAN_SBOM))
        blobs.update(image.blobs)
        index[tag] = image.index_digest
        manifests.append({"digest": image.index_digest, "tags": [tag], "age_days": age,
                          "children": [image.manifests[a] for a in ARCHES]})
        manifests += [{"digest": image.manifests[a], "tags": [], "age_days": age} for a in ARCHES]
    sites = {"site-harbor (air-gapped)": index["4.0.0"], "site-quartz": index["4.2.0"],
             "site-meridian": index["4.4.1"]}
    return manifests, sites, blobs
