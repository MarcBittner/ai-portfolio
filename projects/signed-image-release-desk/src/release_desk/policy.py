"""Pre-publish gates (Dockerfile lint, SBOM, advisories) and registry retention."""

from __future__ import annotations

import re

SEVERITY = ("low", "medium", "high", "critical")


def lint(dockerfile: str) -> list[dict]:
    found = []

    def add(rule: str, line: int, why: str, block: bool = True) -> None:
        found.append({"rule": rule, "line": line, "why": why, "blocks": block})

    users = []
    for n, line in enumerate(dockerfile.splitlines(), 1):
        s = line.strip()
        upper = s.upper()
        if upper.startswith("FROM ") and "@sha256:" not in s:
            add("base-not-pinned", n, "a tag can move; pin the base by digest")
        if upper.startswith("USER "):
            users.append(s.split()[1])
        if re.search(r"apt-get install", s) and "rm -rf /var/lib/apt/lists" not in dockerfile:
            add("apt-cache-kept", n, "package lists stay in the layer", block=False)
        if re.search(r"(curl|wget)[^|]*\|\s*(ba)?sh", s):
            add("pipe-to-shell", n, "runs whatever the server sends at build time")
        if re.search(r"pip install", s) and "--require-hashes" not in s:
            add("deps-not-locked", n, "install from a lock file with hashes")
        if re.search(r"^(ARG|ENV)\s+\w*(TOKEN|SECRET|PASSWORD|KEY)\w*=\S", s, re.I):
            add("secret-in-image", n, "build args and env are readable from the image history")
    if not users or users[-1] in ("root", "0"):
        add("runs-as-root", 0, "no non-root USER in the final stage")
    return found


ADVISORIES = [
    {"id": "SYN-2026-0141", "package": "openssl", "below": "3.0.15", "severity": "critical"},
    {"id": "SYN-2026-0097", "package": "libxml2", "below": "2.12.9", "severity": "high"},
    {"id": "SYN-2026-0210", "package": "requests", "below": "2.32.4", "severity": "medium"},
]


def _ver(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def scan(sbom: dict[str, str], threshold: str = "high") -> list[dict]:
    hits = []
    for a in ADVISORIES:
        have = sbom.get(a["package"])
        if have and _ver(have) < _ver(a["below"]):
            hits.append({**a, "installed": have,
                         "blocks": SEVERITY.index(a["severity"]) >= SEVERITY.index(threshold)})
    return hits


SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def next_version(existing: list[str], change: str) -> str:
    released = [tuple(map(int, m.groups())) for t in existing if (m := SEMVER.match(t))]
    major, minor, patch = max(released, default=(0, 0, 0))
    if change == "breaking":
        return f"{major + 1}.0.0"
    if change == "feature":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def retention(manifests: list[dict], sites: dict[str, str], *, keep_releases: int = 3,
              dev_days: int = 14) -> list[dict]:
    """One decision per manifest. `sites` maps a customer site to the index digest it runs."""
    by_digest = {m["digest"]: m for m in manifests}
    releases = sorted((m for m in manifests if any(SEMVER.match(t) for t in m["tags"])),
                      key=lambda m: m["age_days"])
    keep: dict[str, str] = {}
    for m in releases[:keep_releases]:
        keep[m["digest"]] = f"one of the newest {keep_releases} releases"
    for site, d in sorted(sites.items()):
        if d in by_digest:
            keep.setdefault(d, f"{site} runs it")
    for m in manifests:
        if m["tags"] and not any(SEMVER.match(t) for t in m["tags"]) and m["age_days"] <= dev_days:
            keep.setdefault(m["digest"], f"dev build younger than {dev_days} days")
    # per-arch manifests carry no tag; they live exactly as long as an index that lists them
    for d in list(keep):
        for child in by_digest[d].get("children", []):
            keep.setdefault(child, f"part of kept index {d[7:19]}")
    return [{"digest": m["digest"], "tags": m["tags"], "age_days": m["age_days"],
             "action": "keep" if m["digest"] in keep else "delete",
             "reason": keep.get(m["digest"], "no release, site or recent dev build needs it")}
            for m in manifests]


def naive_untagged(manifests: list[dict]) -> list[str]:
    """The common rule 'expire untagged', shown for comparison."""
    return [m["digest"] for m in manifests if not m["tags"]]


def broken_by(deleted: set[str], manifests: list[dict], sites: dict[str, str]) -> list[str]:
    by_digest = {m["digest"]: m for m in manifests}
    return sorted(site for site, d in sites.items()
                  if d in deleted or deleted & set(by_digest.get(d, {}).get("children", [])))
