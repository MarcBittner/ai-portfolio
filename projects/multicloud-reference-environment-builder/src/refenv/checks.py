"""Deterministic checks on the spec and on the generated files. Each finding carries computed evidence."""

from __future__ import annotations

import io
import re

import hcl2
import yaml

from . import cost
from .spec import SECRET_WORDS, Service

CLOUD_SPECIFIC = {
    ("cloud",), ("ingress", "className"), ("ingress", "annotations"), ("persistence", "storageClass"),
    ("queue", "provider"), ("serviceAccount", "annotations"),
}


def finding(fid: str, severity: str, title: str, evidence: str, fix: str = "") -> dict:
    return {"id": fid, "severity": severity, "title": title, "evidence": evidence, "fix": fix}


def spec_findings(s: Service) -> list[dict]:
    out: list[dict] = []
    if not s.tag or s.tag == "latest":
        out.append(finding("IMAGE_TAG_UNPINNED", "high", "Image tag is not pinned", f"tag is {s.tag or 'empty'!r}; a rollout or a node restart can pull different code.", "Pin an immutable tag or digest."))
    if s.cpu_limit is None or s.mem_limit_mb is None:
        missing = [n for n, v in (("CPU", s.cpu_limit), ("memory", s.mem_limit_mb)) if v is None]
        out.append(finding("NO_RESOURCE_LIMITS", "high", "No resource limits", f"{' and '.join(missing)} limit missing; one runaway pod can starve its node.", "Set limits at 2x the request."))
    if s.replicas < 2 and s.slo >= 99.9:
        out.append(finding("SINGLE_REPLICA_SLO", "high", "One replica cannot meet the SLO", f"{s.replicas} replica with a {s.slo}% target: every deploy and node drain is an outage.", "Run at least 2 replicas spread over zones."))
    if s.run_as_root:
        out.append(finding("RUNS_AS_ROOT", "high", "Container runs as root", "run_as_root is true; the chart sets runAsNonRoot otherwise.", "Run as a non-root user."))
    plain = sorted(k for k, v in s.env.items() if SECRET_WORDS.search(k) and not v.startswith("secretref:"))
    if plain:
        out.append(finding("PLAINTEXT_SECRET", "high", "Secret value in plain environment", f"{', '.join(plain)} set as literal env values; they would land in Git.", "Move to secret_env (External Secrets)."))
    if not s.health_path:
        out.append(finding("NO_HEALTH_PATH", "medium", "No health endpoint declared", "probes fall back to /health; the service must answer there.", "Declare health_path."))
    ev = cost.evaluate(s)
    if ev["availability"] < s.slo:
        out.append(finding("SLO_UNREACHABLE", "high", "Modelled uptime is below the SLO",
                           f"{'+'.join(ev['clouds'])} give {ev['availability']}% against {s.slo}%: {ev['downtime_min_30d']} min down per 30 days against {ev['allowed_min_30d']} allowed.", "Add a second cloud or raise replicas."))
    if ev["monthly"] > s.budget_usd:
        out.append(finding("OVER_BUDGET", "medium", "Monthly cost is over budget", f"${ev['monthly']} against ${s.budget_usd} for {'+'.join(ev['clouds'])}.", "Reduce the number of clouds."))
    return out


def parse_hcl(text: str) -> dict:
    return hcl2.load(io.StringIO(text))


def terraform_findings(files: dict[str, str]) -> list[dict]:
    out: list[dict] = []
    for path, text in files.items():
        if not path.endswith(".tf"):
            continue
        try:
            doc = parse_hcl(text)
        except Exception as exc:
            out.append(finding("TF_SYNTAX", "high", f"{path} does not parse", str(exc)[:200]))
            continue
        providers = doc.get("terraform", [{}])[0].get("required_providers", [{}])[0]
        unpinned = [n for n, p in providers.items() if isinstance(p, dict) and not re.match(r"^~>|^=", str(p.get("version", "")).strip('"'))]
        if unpinned:
            out.append(finding("TF_PROVIDER_UNPINNED", "high", f"{path}: provider version not pinned", ", ".join(unpinned)))
        if re.search(r'"0\.0\.0\.0/0"\s*[\],]', text):
            out.append(finding("TF_OPEN_API_SERVER", "high", f"{path}: open to the world", "0.0.0.0/0 appears as an allowed range"))
        if "tags" not in text and "labels" not in text:
            out.append(finding("TF_UNTAGGED", "medium", f"{path}: no tags or labels", "cost allocation needs them"))
    return out


def _flat(d: dict, prefix: tuple = ()) -> dict[tuple, object]:
    out: dict[tuple, object] = {}
    for k, v in d.items():
        if isinstance(v, dict) and (prefix + (k,)) not in CLOUD_SPECIFIC and v:
            out.update(_flat(v, prefix + (k,)))
        else:
            out[prefix + (k,)] = v
    return out


def parity(files: dict[str, str]) -> dict:
    """The same service on every cloud: only the cloud-specific keys may differ between values files."""
    vals = {p.split("values-")[1][:-5]: _flat(yaml.safe_load(t)) for p, t in files.items() if p.startswith("helm/values-")}
    if len(vals) < 2:
        return {"clouds": list(vals), "same_keys": True, "differing": [], "unexpected": []}
    keys = [set(v) for v in vals.values()]
    same = all(k == keys[0] for k in keys)
    differing = sorted({k for k in keys[0] for v in vals.values() if v.get(k) != next(iter(vals.values())).get(k)})
    unexpected = [".".join(k) for k in differing if k not in CLOUD_SPECIFIC]
    return {"clouds": list(vals), "same_keys": same, "differing": [".".join(k) for k in differing], "unexpected": unexpected}


def helm_findings(files: dict[str, str]) -> list[dict]:
    out: list[dict] = []
    p = parity(files)
    if not p["same_keys"] or p["unexpected"]:
        out.append(finding("HELM_DRIFT", "high", "Values differ between clouds beyond the cloud-specific keys", f"unexpected: {', '.join(p['unexpected']) or 'key sets differ'}"))
    for path, text in files.items():
        if not path.startswith("helm/values-"):
            continue
        v = yaml.safe_load(text)
        if not v["securityContext"]["runAsNonRoot"]:
            out.append(finding("HELM_ROOT", "high", f"{path}: runAsNonRoot is false", "container would run as root"))
        if v["image"]["tag"] in ("", "latest"):
            out.append(finding("HELM_UNPINNED", "high", f"{path}: image tag unpinned", str(v["image"]["tag"] or "empty")))
    return out


def gitops_findings(files: dict[str, str]) -> list[dict]:
    doc = yaml.safe_load(files["gitops/applicationset.yaml"])
    src = doc["spec"]["template"]["spec"]
    out: list[dict] = []
    if src["source"]["targetRevision"] in ("HEAD", "main", "master"):
        out.append(finding("GITOPS_FLOATING_REVISION", "high", "Argo CD follows a moving branch", src["source"]["targetRevision"]))
    if not src["syncPolicy"].get("automated", {}).get("selfHeal"):
        out.append(finding("GITOPS_NO_SELFHEAL", "medium", "Drift is not reverted", "selfHeal is off"))
    return out


def artifact_findings(files: dict[str, str]) -> list[dict]:
    return terraform_findings(files) + helm_findings(files) + gitops_findings(files)
