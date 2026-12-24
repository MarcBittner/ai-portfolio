import json

import pytest

REG = "ghcr.io/example"
OLD, NEW = "3.0.0-1", "3.0.0-2"
SHARED = "example/platform/.github/workflows/build.yml@v3"


def image(repo, digest, base, pkgs, *, tag="t", built="2026-12-01", signed=True, installs=()):
    return {
        "repository": f"{REG}/{repo}", "tag": tag, "digest": f"sha256:{digest}", "base": f"sha256:{base}",
        "built": built, "signed": signed, "installs": list(installs), "packages": pkgs,
    }


def values(**services):
    lines = ["services:"]
    for name, digest in services.items():
        lines += [f"  {name}:", "    image:", f"      repository: {REG}/{name}", "      tag: t"]
        if digest:
            lines.append(f"      digest: sha256:{digest}")
    return "\n".join(lines) + "\n"


def pods(**services):
    """The part of `kubectl get pods -o json` that says what runs. A list means one pod per digest."""
    items = []
    for name, digests in services.items():
        for digest in [digests] if isinstance(digests, str) else digests:
            items.append({"metadata": {"name": name}, "status": {"phase": "Running", "containerStatuses": [
                {"name": name, "image": f"{REG}/{name}:t", "imageID": f"{REG}/{name}@sha256:{digest}"}]}})
    return json.dumps({"kind": "List", "items": items})


@pytest.fixture
def files():
    """One shared base, rebuilt with the fix, and one service per way the fix can fail to arrive."""
    install = "apt-get update && apt-get install -y libxml2"
    registry = [
        image("base", "b0", "u0", {"libssl3": OLD}, tag="1"),
        image("base", "b1", "u1", {"libssl3": NEW}, tag="1", built="2026-12-10"),
        image("shipped", "s0", "b0", {"libssl3": OLD}),
        image("shipped", "s1", "b1", {"libssl3": NEW}, built="2026-12-11"),
        image("stale", "t0", "b0", {"libssl3": OLD}),
        image("pinned", "p0", "b0", {"libssl3": OLD}),
        image("cached", "c0", "b1", {"libssl3": NEW, "libxml2": OLD}, built="2026-12-11", installs=[install]),
    ]
    out = {
        "platform.yaml": f"registry: {REG}\nenvironments: [dev, customer]\nshared_workflow: {SHARED}\n"
        "today: '2026-12-24'\n",
        "apt-index.json": json.dumps({"libssl3": NEW, "libxml2": NEW}),
        "scan.json": json.dumps({"Results": [{"Vulnerabilities": [
            {"VulnerabilityID": "CVE-2099-0001", "PkgName": "libssl3", "FixedVersion": NEW, "Severity": "CRITICAL"},
            {"VulnerabilityID": "CVE-2099-0002", "PkgName": "libxml2", "FixedVersion": NEW, "Severity": "HIGH"},
        ]}]}),
        "registry.json": json.dumps({"images": registry}),
        "envs/dev/values.yaml": values(shipped="s1", stale="t0", pinned="p0", cached="c0"),
        "envs/customer/values.yaml": values(shipped="s0", stale="t0", pinned="p0", cached="c0"),
        "envs/dev/pods.json": pods(shipped="s1", stale="t0", pinned="p0", cached="c0"),
        "envs/customer/pods.json": pods(shipped="s0", stale="t0", pinned="p0", cached="c0"),
        "bases/base/Dockerfile": "FROM upstream:1\n",
        "repos/shipped/Dockerfile": f"FROM {REG}/base:1\n",
        "repos/stale/Dockerfile": f"FROM {REG}/base:1\n",
        "repos/pinned/Dockerfile": f"FROM {REG}/base:1@sha256:b0\n",
        "repos/cached/Dockerfile": f"FROM {REG}/base:1\nRUN {install}\n",
    }
    for name in ("shipped", "stale", "pinned", "cached"):
        out[f"repos/{name}/.github/workflows/build.yml"] = f"jobs:\n  b:\n    uses: {SHARED}\n"
    return out
