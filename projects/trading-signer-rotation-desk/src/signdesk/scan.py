"""Deterministic checks over Terraform, Kubernetes manifests and CI files. These decide
whether a change may merge; nothing a model says can clear one of them."""
from __future__ import annotations

import re

import yaml

LONG_LIVED = re.compile(r"AWS_SECRET_ACCESS_KEY|aws-secret-access-key", re.I)
LITERAL_SECRET = re.compile(r"(?i)(secret|token|password|private[_-]?key|api[_-]?key)")


def _finding(rule: str, severity: str, path: str, detail: str) -> dict:
    return {"rule": rule, "severity": severity, "path": path, "detail": detail}


def _blocks(text: str):
    """Top-level HCL blocks as (header, body)."""
    for m in re.finditer(r"^(resource|data)\s+\"([^\"]+)\"\s+\"([^\"]+)\"\s*\{", text, re.M):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        yield (m.group(2), m.group(3)), text[m.end():i - 1]


def scan_terraform(path: str, text: str) -> list[dict]:
    text = re.sub(r"(?m)^\s*(#|//).*$", "", text)
    out = []
    for (kind, name), body in _blocks(text):
        where = f"{path}: {kind}.{name}"
        if kind == "aws_eks_cluster" and not re.search(r"endpoint_public_access\s*=\s*false", body):
            out.append(_finding("eks-public-endpoint", "block", where, "the cluster API is reachable from the internet"))
        if kind == "aws_kms_key":
            symmetric = "SIGN_VERIFY" not in body
            if symmetric and not re.search(r"enable_key_rotation\s*=\s*true", body):
                out.append(_finding("kms-no-rotation", "block", where, "symmetric key without automatic rotation"))
        if kind.startswith("aws_iam"):
            if re.search(r"\"kms:\*\"|\"\*:\*\"|actions\s*=\s*\[\s*\"\*\"|Action\s*=\s*\"\*\"", body):
                out.append(_finding("iam-wildcard-action", "block", where, "wildcard action on a policy that can reach the signing key"))
            if "kms:Sign" in body and re.search(r"(resources|Resource)\s*=\s*\[?\s*\"\*\"", body):
                out.append(_finding("sign-any-key", "block", where, "kms:Sign is allowed on every key"))
        if kind == "aws_security_group" and re.search(r"ingress\s*\{[^}]*0\.0\.0\.0/0", body, re.S):
            ports = re.findall(r"from_port\s*=\s*(\d+)", body)
            if any(p != "443" for p in ports):
                out.append(_finding("open-ingress", "block", where, "ingress from anywhere on a port other than 443"))
    return out


def scan_k8s(path: str, text: str) -> list[dict]:
    try:
        docs = [d for d in yaml.safe_load_all(text) if isinstance(d, dict)]
    except yaml.YAMLError:
        return [_finding("unparseable", "block", path, "manifest is not valid YAML")]
    out = []
    for doc in docs:
        if doc.get("kind") not in ("Deployment", "StatefulSet", "Job"):
            continue
        spec = doc.get("spec", {}).get("template", {}).get("spec", {})
        pod_nonroot = spec.get("securityContext", {}).get("runAsNonRoot") is True
        for c in spec.get("containers", []):
            where = f"{path}: {doc['metadata']['name']}/{c.get('name')}"
            ctx = c.get("securityContext") or {}
            if ctx.get("privileged"):
                out.append(_finding("privileged-container", "block", where, "privileged container beside signing credentials"))
            if not (pod_nonroot or ctx.get("runAsNonRoot")):
                out.append(_finding("runs-as-root", "block", where, "no runAsNonRoot"))
            if "@sha256:" not in str(c.get("image", "")):
                out.append(_finding("image-not-pinned", "block", where, "image tag can be re-pointed; pin by digest"))
            for env in c.get("env") or []:
                if "value" in env and LITERAL_SECRET.search(env.get("name", "")) and not str(env["name"]).endswith("_ARN"):
                    out.append(_finding("plaintext-secret", "block", where, f"{env['name']} is a literal in the manifest"))
            if not c.get("resources", {}).get("limits"):
                out.append(_finding("no-limits", "warn", where, "no resource limits"))
    return out


def scan_ci(path: str, text: str) -> list[dict]:
    out = []
    if LONG_LIVED.search(text):
        out.append(_finding("static-cloud-keys", "block", path, "long-lived AWS keys in CI; use OIDC to assume a role"))
    for m in re.finditer(r"uses:\s*([^\s#]+)", text):
        ref = m.group(1)
        if "@" in ref and not re.search(r"@[0-9a-f]{40}$", ref):
            out.append(_finding("action-not-pinned", "block", path, f"{ref} is a movable ref; pin to a commit"))
    if "pull_request_target" in text:
        out.append(_finding("pr-target", "block", path, "pull_request_target runs fork code with repository secrets"))
    return out


def scan_file(path: str, text: str) -> list[dict]:
    if path.endswith(".tf"):
        return scan_terraform(path, text)
    if "workflow" in path or "gitlab-ci" in path:
        return scan_ci(path, text)
    if path.endswith((".yaml", ".yml")):
        return scan_k8s(path, text)
    return []
