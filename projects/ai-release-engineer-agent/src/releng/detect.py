"""Deterministic detectors: the five problem classes the review looks for."""

from __future__ import annotations

from releng.data import SEVERITY_RANK, Env, content_hash
from releng.versions import affected, is_exact, satisfies, vt


def advisories_for(env: Env, name: str) -> list[dict]:
    p = env.pkgs[name]
    return [a for a in env.advisories if a["package"] == name
            and affected(a["introduced"], a["fixed"], p.version)]


def latest_satisfying(env: Env, name: str) -> str:
    p = env.pkgs[name]
    ok = [e["version"] for e in env.catalog[name] if satisfies(p.spec or "*", e["version"])]
    return max(ok, key=vt)


def detect(env: Env) -> list[dict]:
    found = []
    for p in env.pkgs.values():
        for a in advisories_for(env, p.name):
            rebuild = len(env.dependents(p.name))
            where = ("declared in the manifest" if p.direct else
                     "pulled in by " + ", ".join(sorted(
                         q.name for q in env.pkgs.values() if p.name in q.deps)))
            found.append({
                "id": "vuln-direct" if p.direct else "vuln-transitive",
                "pkg": p.name, "severity": a["severity"],
                "title": ("Vulnerable direct dependency" if p.direct
                          else "Vulnerable transitive dependency"),
                "evidence": f"{p.name} {p.version} is affected by {a['id']} (CVSS {a['cvss']}, "
                            f"fixed in {a['fixed']}): {a['summary']}. {where.capitalize()}; "
                            f"{rebuild} packages rebuild if it changes",
                "advisory": a["id"]})
        if p.spec and not is_exact(p.spec):
            latest = latest_satisfying(env, p.name)
            found.append({
                "id": "unpinned", "pkg": p.name, "severity": "medium",
                "title": "Floating version spec",
                "evidence": f"manifest spec '{p.spec}' accepts {latest} today, the lock has "
                            f"{p.version}: a fresh resolve gives a different build"})
        if p.lock_hash != p.sbom_hash:
            found.append({
                "id": "hash-mismatch", "pkg": p.name, "severity": "high",
                "title": "Lockfile and SBOM disagree on content hash",
                "evidence": f"{p.name} {p.version}: lock {p.lock_hash[:12]}, SBOM "
                            f"{p.sbom_hash[:12]}, a reproducible build gives "
                            f"{content_hash(p.name, p.version)[:12]}"})
        if not p.attested:
            found.append({
                "id": "no-provenance", "pkg": p.name, "severity": "medium",
                "title": "No signed provenance",
                "evidence": f"{p.name} {p.version} was fetched from '{p.source}' with no "
                            f"attestation, so nothing ties the bytes to a source build"})
    return sorted(found, key=lambda f: (SEVERITY_RANK[f["severity"]], f["pkg"], f["id"]))
