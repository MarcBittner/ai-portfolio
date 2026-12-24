"""An invented platform: 14 services, two shared bases, three environments, one week after a base image fix."""

import copy
import hashlib
import json

import yaml

REG = "ghcr.io/example"
SHARED = "example/platform/.github/workflows/build.yml@v3"
PY = "docker.io/library/python"
NODE = "docker.io/library/node"
STATIC = "gcr.io/distroless/static-debian12"

SSL_OLD, SSL_NEW = "3.0.15-1~deb12u1", "3.0.16-1~deb12u1"
XML_OLD, XML_NEW = "2.9.14+dfsg-1.3~deb12u1", "2.9.14+dfsg-1.3~deb12u2"

BASE_RUN = "apt-get update && apt-get install -y --no-install-recommends ca-certificates libpq5"
XML_RUN = "apt-get update && apt-get install -y --no-install-recommends libxml2"
BASE_PKGS = {"ca-certificates": "20230311", "libpq5": "15.10-0+deb12u1"}


def _digest(seed: str) -> str:
    return "sha256:" + hashlib.sha256(seed.encode()).hexdigest()


def _image(repository, seed, built, packages, *, tag=None, base="", signed=True, installs=()):
    digest = _digest(seed)
    return {"repository": repository, "tag": tag or f"sha-{digest[7:14]}", "digest": digest, "built": built,
            "base": base, "signed": signed, "cache_hit": False, "installs": list(installs), "packages": packages}


def _pod(env, name, image):
    suffix = hashlib.sha256(f"{env}/{name}".encode()).hexdigest()[:5]
    return {"metadata": {"name": f"{name}-{suffix}", "namespace": env}, "status": {"phase": "Running", "containerStatuses": [
        {"name": name, "ready": True, "image": f"{image['repository']}:{image['tag']}",
         "imageID": f"{image['repository']}@{image['digest']}"}]}}


def files() -> dict[str, str]:
    images = []

    def record(*args, **kwargs):
        images.append(_image(*args, **kwargs))
        return images[-1]

    py_old = record(PY, "py-old", "2026-11-18T06:00", {"libssl3": SSL_OLD}, tag="3.11-slim-bookworm")
    py_new = record(PY, "py-new", "2026-12-13T06:00", {"libssl3": SSL_NEW}, tag="3.11-slim-bookworm")
    node = record(NODE, "node", "2026-11-18T06:00", {"libssl3": SSL_OLD}, tag="20-bookworm-slim")
    static = record(STATIC, "static", "2026-11-02T06:00", {"tzdata": "2025b-0+deb12u1"}, tag="nonroot")

    bases = {}
    for key, upstream, built in (("old", py_old, "2026-11-20T09:00"), ("new", py_new, "2026-12-15T09:00")):
        bases[key] = record(f"{REG}/base-python", f"base-python-{key}", built,
                            {**upstream["packages"], **BASE_PKGS}, tag="3.11", base=upstream["digest"],
                            installs=[BASE_RUN])
    node_base = record(f"{REG}/base-node", "base-node", "2026-11-20T10:00", node["packages"], tag="20",
                       base=node["digest"])

    envs: dict[str, dict] = {"dev": {}, "demo": {}, "customer": {}}

    def build(name, key, built, *, xml=False, signed=True):
        base = bases[key]
        packages = {**base["packages"], **({"libxml2": XML_OLD} if xml else {})}
        return record(f"{REG}/{name}", f"{name}-{built}", built, packages, base=base["digest"], signed=signed,
                      installs=[XML_RUN] if xml else [])

    def deploy(name, dev, demo, customer):
        for env, image in zip(envs, (dev, demo, customer), strict=True):
            envs[env][name] = {"image": {"repository": image["repository"], "tag": image["tag"],
                                         "digest": image["digest"]}}

    old, new = "2026-11-24T11:00", "2026-12-16T11:00"
    for name in ("api-gateway", "auth-bridge", "graph-query", "search-indexer"):
        before, after = build(name, "old", old), build(name, "new", new)
        deploy(name, after, after, before)
    for name in ("ingest-worker", "notifier", "scheduler"):
        before = build(name, "old", old)
        deploy(name, before, before, before)
    for name in ("reasoning", "tool-server"):
        before, after = build(name, "old", old), build(name, "old", new)
        deploy(name, after, after, before)
    for name in ("file-parser", "report-builder"):
        before, after = build(name, "old", old, xml=True), build(name, "new", new, xml=True)
        deploy(name, after, after, before)
    before = build("exporter", "old", old)
    build("exporter", "new", new, signed=False)
    deploy("exporter", before, before, before)
    audit = build("audit-log", "new", new)
    deploy("audit-log", audit, audit, audit)
    web = record(f"{REG}/web-app", "web-app", old, static["packages"], base=static["digest"])
    deploy("web-app", web, web, web)
    pods = {env: {"apiVersion": "v1", "kind": "List", "items": [
        _pod(env, name, entry["image"]) for name, entry in sorted(services.items())]} for env, services in envs.items()}
    # Merged to git for the customer, never synced: the pod above keeps the old digest.
    envs["customer"]["graph-query"] = copy.deepcopy(envs["demo"]["graph-query"])
    # A tag that was pushed over by hand: git names no digest and the running one has no record.
    del envs["customer"]["search-indexer"]["image"]["digest"]
    status = next(p for p in pods["customer"]["items"] if p["metadata"]["name"].startswith("search-indexer"))["status"]
    status["containerStatuses"][0]["imageID"] = f"{REG}/search-indexer@{_digest('search-indexer-by-hand')}"

    out = {
        "platform.yaml": yaml.safe_dump({"registry": REG, "environments": list(envs), "shared_workflow": SHARED,
                                         "today": "2026-12-24"}, sort_keys=False),
        "scan.json": json.dumps({"SchemaVersion": 2, "Results": [{"Target": "platform images", "Vulnerabilities": [
            {"VulnerabilityID": "DEMO-2026-0001", "PkgName": "libssl3", "FixedVersion": SSL_NEW,
             "Severity": "CRITICAL", "PublishedDate": "2026-12-12T00:00:00Z"},
            {"VulnerabilityID": "DEMO-2026-0002", "PkgName": "libxml2", "FixedVersion": XML_NEW,
             "Severity": "HIGH", "PublishedDate": "2026-12-19T00:00:00Z"},
        ]}]}, indent=2),
        "apt-index.json": json.dumps({"libssl3": SSL_NEW, "libxml2": XML_NEW, **BASE_PKGS}, indent=2),
        "registry.json": json.dumps({"images": images}, indent=1),
        "bases/base-python/Dockerfile": (
            "# Shared base. The pin below moved to the fixed upstream image on 2026-12-15.\n"
            f"FROM {PY}:3.11-slim-bookworm@{py_new['digest']}\n"
            f"RUN {BASE_RUN}\nRUN useradd --system app\n"),
        "bases/base-node/Dockerfile": f"FROM {NODE}:20-bookworm-slim\nRUN corepack enable\n",
    }
    for env, services in envs.items():
        out[f"envs/{env}/values.yaml"] = yaml.safe_dump({"services": dict(sorted(services.items()))},
                                                        sort_keys=False)
        out[f"envs/{env}/pods.json"] = json.dumps(pods[env], indent=1)
    for name in sorted(envs["dev"]):
        module = name.replace("-", "_")
        ref = f"{REG}/base-python:3.11"
        if name in ("reasoning", "tool-server"):
            ref += f"@{bases['old']['digest']}"
        extra = f"RUN {XML_RUN}\n" if name in ("file-parser", "report-builder") else ""
        out[f"repos/{name}/Dockerfile"] = (
            f"FROM {ref}\n{extra}WORKDIR /app\nCOPY pyproject.toml .\nCOPY src/ src/\n"
            f'RUN pip install --no-cache-dir .\nUSER app\nCMD ["python", "-m", "{module}"]\n')
        workflow = (
            "name: build\non:\n  push:\n    branches: [main]\n    paths: ['src/**', 'Dockerfile']\n"
            f"jobs:\n  build:\n    uses: {SHARED}\n    secrets: inherit\n")
        if name == "exporter":
            workflow = (
                "name: build\non:\n  push:\n    branches: [main]\njobs:\n  build:\n    runs-on: ubuntu-latest\n"
                "    steps:\n      - uses: actions/checkout@v4\n      - uses: docker/build-push-action@v6\n"
                f"        with:\n          push: true\n          tags: {REG}/exporter:latest\n")
        out[f"repos/{name}/.github/workflows/build.yml"] = workflow
    out["repos/web-app/Dockerfile"] = (
        f"ARG REGISTRY={REG}\nFROM ${{REGISTRY}}/base-node:20@{node_base['digest']} AS build\nWORKDIR /src\n"
        "COPY . .\nRUN npm ci && npm run build\n"
        f"FROM {STATIC}:nonroot\nCOPY --from=build /src/dist /srv\nCOPY --from=build /src/server /server\n"
        'CMD ["/server"]\n')
    return out
