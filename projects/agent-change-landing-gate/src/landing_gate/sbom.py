"""SBOM per target, vulnerability and licence checks, and a signed attestation."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re

from .graph import Graph
from .repo import ADVISORIES, DENIED_LICENSES, LICENSES


def _ver(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def sbom(tree: dict[str, str], target: str) -> list[dict]:
    g = Graph(tree)
    comps = []
    for m in g.modules_of(target):
        v = g.mods.get(m, "0.0.0")
        lic = LICENSES.get(m, "UNKNOWN")
        comps.append({"name": m, "version": v, "purl": f"pkg:golang/{m}@v{v}", "license": lic, "denied": lic in DENIED_LICENSES or lic == "UNKNOWN"})
    for m in re.finditer(r"^FROM\s+(\S+)", tree.get("deploy/Dockerfile", ""), re.M):
        ref = m.group(1)
        name, _, dig = ref.partition("@")
        comps.append({"name": name.split(":")[0], "version": dig[:19] or name.partition(":")[2] or "latest", "purl": f"pkg:oci/{name.split(':')[0]}", "license": "n/a", "denied": False,
                      "pinned": bool(dig)})
    return comps


def vulns(components: list[dict]) -> list[dict]:
    out = []
    for c in components:
        for a in ADVISORIES:
            if c["name"] == a["module"] and _ver(c["version"]) < _ver(a["fixed_in"]):
                out.append({**a, "component": c["name"], "version": c["version"]})
    return out


def diff(old: list[dict], new: list[dict]) -> dict:
    o = {c["name"]: c for c in old}
    n = {c["name"]: c for c in new}
    return {
        "added": sorted(n[k]["purl"] for k in n.keys() - o.keys()),
        "removed": sorted(o[k]["purl"] for k in o.keys() - n.keys()),
        "changed": sorted(f"{k}: {o[k]['version']} -> {n[k]['version']}" for k in n.keys() & o.keys() if o[k]["version"] != n[k]["version"]),
    }


def canonical(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _key() -> bytes:
    return os.environ.get("ATTEST_KEY", "demo-signing-key-not-a-secret").encode()


def attest(subject: str, comps: list[dict], commit: str, decision: str) -> dict:
    body = {"subject": f"sha256:{subject}", "sbom_sha256": hashlib.sha256(canonical(comps)).hexdigest(), "source": commit, "builder": "landing-gate/demo", "decision": decision}
    return {**body, "signature": hmac.new(_key(), canonical(body), hashlib.sha256).hexdigest()}


def verify(att: dict, comps: list[dict]) -> dict:
    body = {k: v for k, v in att.items() if k != "signature"}
    sig_ok = hmac.compare_digest(att.get("signature", ""), hmac.new(_key(), canonical(body), hashlib.sha256).hexdigest())
    sbom_ok = body.get("sbom_sha256") == hashlib.sha256(canonical(comps)).hexdigest()
    return {"signature_valid": sig_ok, "sbom_matches": sbom_ok, "ok": sig_ok and sbom_ok}
