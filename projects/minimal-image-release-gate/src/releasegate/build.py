"""Turns a rock-style YAML definition into an OCI image: layer, config, manifest per platform, then an index."""

import gzip
import hashlib
import io
import json
import re
import tarfile

import yaml

from .catalog import ARCHIVE, PLATFORMS

USERS = {"_daemon_": 584792}
MAX_DEFINITION = 4000


class DefinitionError(ValueError):
    pass


def parse(text: str, expected_name: str | None = None) -> dict:
    if len(text) > MAX_DEFINITION:
        raise DefinitionError(f"definition is longer than {MAX_DEFINITION} characters")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise DefinitionError(f"not valid YAML: {str(exc).splitlines()[0]}") from exc
    if not isinstance(data, dict):
        raise DefinitionError("definition must be a YAML mapping")
    for key in ("name", "version", "base", "platforms", "services", "parts"):
        if key not in data:
            raise DefinitionError(f"missing key: {key}")
    if not isinstance(data["name"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", data["name"]):
        raise DefinitionError("name must be lower case letters, digits and dashes")
    if expected_name and data["name"] != expected_name:
        raise DefinitionError(f"name must stay {expected_name}")
    platforms = data["platforms"]
    if not isinstance(platforms, list) or not platforms or any(p not in PLATFORMS for p in platforms):
        raise DefinitionError(f"platforms must be a list drawn from {', '.join(PLATFORMS)}")
    services = data["services"]
    if not isinstance(services, dict) or not services:
        raise DefinitionError("services must name at least one service")
    for service in services.values():
        if not isinstance(service, dict) or not str(service.get("command", "")).startswith("/"):
            raise DefinitionError("every service needs an absolute command")
        if "port" in service and not isinstance(service["port"], int):
            raise DefinitionError("port must be a number")
    if data.get("run-user") not in (None, *USERS):
        raise DefinitionError(f"run-user must be one of: {', '.join(USERS)}")
    budget = data.get("size-budget-mb")
    if not isinstance(budget, int) or budget <= 0:
        raise DefinitionError("size-budget-mb must be a positive whole number")
    if not isinstance(data["parts"], dict):
        raise DefinitionError("parts must be a mapping")
    wanted = []
    for part in data["parts"].values():
        packages = part.get("stage-packages") if isinstance(part, dict) else None
        if not isinstance(packages, list):
            raise DefinitionError("every part needs a stage-packages list")
        wanted += [str(p) for p in packages]
    if not wanted:
        raise DefinitionError("no packages to stage")
    for item in wanted:
        package, _, slice_name = item.partition("_")
        if package not in ARCHIVE:
            raise DefinitionError(f"unknown package: {package}")
        if slice_name and slice_name not in ARCHIVE[package]["slices"]:
            raise DefinitionError(f"{package} has no slice called {slice_name}")
    data["packages"] = sorted(set(wanted))
    return data


def resolve(packages: list[str], versions: dict) -> tuple[dict, dict]:
    """Return (path -> (mode, KiB, package)) and (package -> version). A bare name installs the whole package."""
    files, installed = {}, {}
    for item in packages:
        package, _, slice_name = item.partition("_")
        entry = ARCHIVE[package]
        chosen = entry["slices"][slice_name] if slice_name else [
            *(f for group in entry["slices"].values() for f in group), *entry["extra"]]
        for path, mode, kib in chosen:
            files[path] = (mode, kib, package)
        installed[package] = versions[package]
    return files, installed


def sha256(blob: bytes) -> str:
    return "sha256:" + hashlib.sha256(blob).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _layer(files: dict, installed: dict, platform: str) -> tuple[bytes, str]:
    status = "".join(f"Package: {p}\nVersion: {v}\nArchitecture: {platform}\n\n" for p, v in sorted(installed.items()))
    contents = {"var/lib/dpkg/status": (0o644, status.encode())}
    for path, (mode, _, package) in files.items():
        contents[path] = (mode, f"placeholder: {package} {installed[package]} {platform} /{path}\n".encode())
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for path in sorted(contents):
            mode, body = contents[path]
            info = tarfile.TarInfo(path)
            info.size, info.mode = len(body), mode
            tar.addfile(info, io.BytesIO(body))
    return gzip.compress(raw.getvalue(), mtime=0), sha256(raw.getvalue())


def build(definition: dict, versions: dict) -> dict:
    files, installed = resolve(definition["packages"], versions)
    user = str(USERS.get(definition.get("run-user"), 0))
    service = next(iter(definition["services"].values()))
    blobs, manifests, platforms = {}, [], {}

    def put(blob: bytes) -> dict:
        digest = sha256(blob)
        blobs[digest] = blob
        return {"digest": digest, "size": len(blob)}

    for platform in definition["platforms"]:
        layer, diff_id = _layer(files, installed, platform)
        config = {"architecture": platform, "os": "linux",
                  "config": {"User": user, "Entrypoint": [service["command"]]},
                  "rootfs": {"type": "layers", "diff_ids": [diff_id]}}
        manifest = {
            "schemaVersion": 2, "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {"mediaType": "application/vnd.oci.image.config.v1+json", **put(canonical(config))},
            "layers": [{"mediaType": "application/vnd.oci.image.layer.v1.tar+gzip", **put(layer)}],
        }
        descriptor = put(canonical(manifest))
        manifests.append({"mediaType": manifest["mediaType"], **descriptor,
                          "platform": {"architecture": platform, "os": "linux"}})
        platforms[platform] = {"manifest": manifest, "layer": layer, "digest": descriptor["digest"]}
    index = {"schemaVersion": 2, "mediaType": "application/vnd.oci.image.index.v1+json", "manifests": manifests,
             "annotations": {"org.opencontainers.image.version": str(definition["version"]),
                             "org.opencontainers.image.base.name": str(definition["base"])}}
    return {"index": index, "digest": put(canonical(index))["digest"], "blobs": blobs, "platforms": platforms,
            "packages": installed, "size_mb": round(sum(f[1] for f in files.values()) / 1024, 1), "user": user}
