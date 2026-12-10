"""The gates. Pure functions over a service's files, so a laptop and a CI runner get the same answer."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass

import yaml

ENVS = ("dev", "staging", "prod")
SECRET_KEY = re.compile(r"(PASSWORD|SECRET|TOKEN|API_KEY|PRIVATE_KEY|DATABASE_URL)", re.I)
SECRET_REF = re.compile(r"^(ssm:/|vault:)")
Files = dict[str, str]


class BadFile(ValueError):
    pass


@dataclass(frozen=True)
class Finding:
    gate: str
    file: str
    line: int
    problem: str
    fix: str


def _yaml(files: Files, path: str) -> dict:
    try:
        doc = yaml.safe_load(files.get(path, "")) or {}
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise BadFile(f"{path} is not valid YAML" + (f" (line {mark.line + 1})" if mark else "")) from exc
    if not isinstance(doc, dict):
        raise BadFile(f"{path} must be a YAML mapping")
    return doc


def _map(doc: dict, key: str) -> dict:
    value = doc.get(key)
    return value if isinstance(value, dict) else {}


def _line(files: Files, path: str, needle: str) -> int:
    for i, text in enumerate(files.get(path, "").splitlines(), 1):
        if needle in text:
            return i
    return 1


def _values(env: str) -> str:
    return f"helm/values-{env}.yaml"


def _python_versions(files: Files) -> dict[str, str]:
    found = {}
    for path, pattern in ((".python-version", r"^\s*(\d+\.\d+)"), ("Dockerfile", r"FROM\s+python:(\d+\.\d+)"),
                          ("ci.yaml", r"python-version:\s*['\"]?(\d+\.\d+)")):
        m = re.search(pattern, files.get(path, ""), re.M)
        if m:
            found[path] = m.group(1)
    return found


def toolchain(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    versions = _python_versions(files)
    want = versions.get("Dockerfile")
    if not want:
        return [Finding("toolchain", "Dockerfile", 1, "No python base image found.", "Build FROM a pinned python:X.Y image.")]
    out = []
    for path in (".python-version", "ci.yaml"):
        got = versions.get(path)
        if got != want:
            out.append(Finding("toolchain", path, _line(files, path, got or "python"),
                               f"{path} uses Python {got or 'unset'} but the image ships Python {want}.", f"Set {path} to {want}."))
    return out


def pinned_deps(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    out = []
    for i, raw in enumerate(files.get("requirements.txt", "").splitlines(), 1):
        req = raw.split("#")[0].strip()
        if req and "==" not in req:
            out.append(Finding("pinned-deps", "requirements.txt", i, f"{req} is not pinned, so a laptop and CI can install different code.",
                               "Pin with == (compile a lock file)."))
    if not files.get("requirements.txt", "").strip():
        out.append(Finding("pinned-deps", "requirements.txt", 1, "No requirements file.", "Add a pinned requirements.txt."))
    return out


def secrets(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    out = []
    for env in envs:
        path = _values(env)
        for key, value in _map(_yaml(files, path), "env").items():
            if SECRET_KEY.search(str(key)) and not SECRET_REF.match(str(value)):
                out.append(Finding("secrets", path, _line(files, path, f"{key}:"), f"{key} is a literal value in {env}.",
                                   f"Reference the secret store: ssm:/{env}/... or vault:..."))
    return out


def config_parity(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    wanted: dict[str, str] = {}
    for env in envs:
        for key in _map(_yaml(files, _values(env)), "env"):
            wanted.setdefault(str(key), env)
    local = {line.split("=")[0].strip() for line in files.get(".env.example", "").splitlines() if "=" in line}
    out = []
    for key, env in sorted(wanted.items()):
        if key not in local:
            out.append(Finding("config-parity", ".env.example", 1, f"{key} is set in {env} but a laptop never sees it.",
                               f"Add {key} to .env.example with a safe local value."))
        for other in envs:
            if key not in _map(_yaml(files, _values(other)), "env"):
                out.append(Finding("config-parity", _values(other), _line(files, _values(other), "env:"),
                                   f"{key} is set in {env} but missing in {other}.", f"Set {key} in {other}."))
    return out


def image(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    out, digests = [], {}
    for env in envs:
        path = _values(env)
        ref = str(_map(_yaml(files, path), "image").get("ref", ""))
        if "@sha256:" not in ref:
            out.append(Finding("same-image", path, _line(files, path, "ref:"), f"{env} deploys {ref or 'no image'}, a tag that can move.",
                               "Pin the digest that CI built."))
        else:
            digests[env] = ref.split("@")[1]
    if len(set(digests.values())) > 1:
        last = envs[-1]
        out.append(Finding("same-image", _values(last), _line(files, _values(last), "ref:"),
                           f"{last} would run a different image from the one tested earlier.", "Promote the same digest; never rebuild per environment."))
    return out


def kubernetes(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    kind = _yaml(files, "service.yaml").get("kind", "api")
    out = []
    for env in envs:
        path = _values(env)
        doc = _yaml(files, path)
        limits = _map(_map(doc, "resources"), "limits")
        if not (limits.get("memory") and limits.get("cpu")):
            out.append(Finding("k8s-baseline", path, _line(files, path, "resources:"), f"No CPU and memory limits in {env}.", "Set resources.limits.cpu and memory."))
        if kind == "api" and not doc.get("readinessProbe"):
            out.append(Finding("k8s-baseline", path, 1, f"No readiness probe in {env}: traffic arrives before the app is ready.", "Add readinessProbe: /health/ready."))
        replicas = doc.get("replicas", 1)
        if env == "prod" and (not isinstance(replicas, int) or replicas < 2):
            out.append(Finding("k8s-baseline", path, _line(files, path, "replicas:"), "One replica in prod: a node drain is an outage.", "Run at least 2 replicas."))
    return out


def events(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    svc = _yaml(files, "service.yaml")
    if svc.get("kind") != "worker":
        return []
    consumer = _map(svc, "consumer")
    out = []
    if not consumer.get("deadLetterQueue"):
        out.append(Finding("event-safety", "service.yaml", _line(files, "service.yaml", "consumer:"), "No dead-letter queue: a bad event blocks the queue or is lost.",
                           "Set consumer.deadLetterQueue."))
    if not consumer.get("idempotencyKey"):
        out.append(Finding("event-safety", "service.yaml", _line(files, "service.yaml", "consumer:"), "No idempotency key: a redelivered event is processed twice.",
                           "Set consumer.idempotencyKey."))
    return out


def observability(files: Files, envs: tuple[str, ...]) -> list[Finding]:
    svc = _yaml(files, "service.yaml")
    out = []
    for env in envs:
        path = _values(env)
        tags = _map(_yaml(files, path), "datadog")
        missing = [t for t in ("service", "env", "version") if not tags.get(t)]
        if missing:
            out.append(Finding("observability", path, _line(files, path, "datadog:"), f"Datadog tags missing in {env}: {', '.join(missing)}.",
                               "Set datadog.service, env and version."))
        elif tags["env"] != env:
            out.append(Finding("observability", path, _line(files, path, "datadog:"), f"{env} reports to Datadog as {tags['env']}.", f"Set datadog.env: {env}."))
    if "prod" in envs and not svc.get("monitors"):
        out.append(Finding("observability", "service.yaml", 1, "No monitor defined: nobody is paged when prod breaks.", "Add a monitors list (error rate, latency)."))
    return out


@dataclass(frozen=True)
class Gate:
    id: str
    title: str
    check: Callable[[Files, tuple[str, ...]], list[Finding]]


GATES = (
    Gate("toolchain", "Laptop, CI and image run the same Python", toolchain),
    Gate("pinned-deps", "Dependencies are pinned", pinned_deps),
    Gate("secrets", "Secrets come from SSM or Vault", secrets),
    Gate("config-parity", "Every setting exists everywhere, laptop included", config_parity),
    Gate("same-image", "One image is built once and promoted", image),
    Gate("k8s-baseline", "Kubernetes limits, probes and replicas", kubernetes),
    Gate("event-safety", "Event consumers survive bad and repeated events", events),
    Gate("observability", "Datadog tags and a monitor", observability),
)


def run(files: Files, target: str) -> dict:
    """Check everything up to and including the target environment."""
    if target not in ENVS:
        raise BadFile(f"target must be one of {', '.join(ENVS)}")
    envs = ENVS[: ENVS.index(target) + 1]
    missing = [p for p in ("service.yaml", *map(_values, envs)) if p not in files]
    if missing:
        raise BadFile(f"missing file: {', '.join(missing)}")
    gates = []
    for gate in GATES:
        found = gate.check(files, envs)
        gates.append({"id": gate.id, "title": gate.title, "passed": not found, "findings": [asdict(f) for f in found]})
    digest = hashlib.sha256(json.dumps([target, gates], sort_keys=True).encode()).hexdigest()[:12]
    return {"service": str(_yaml(files, "service.yaml").get("name", "unnamed")), "target": target,
            "passed": all(g["passed"] for g in gates), "gates": gates, "verdict_id": digest}


def promote(files: Files, target: str, approver: str) -> dict:
    result = run(files, target)
    if not result["passed"]:
        failed = [g["id"] for g in result["gates"] if not g["passed"]]
        return {"promoted": False, "reason": f"gates failing: {', '.join(failed)}", "verdict_id": result["verdict_id"]}
    if target == "prod" and not approver.strip():
        return {"promoted": False, "reason": "prod needs a named approver", "verdict_id": result["verdict_id"]}
    by = f", approved by {approver.strip()}" if target == "prod" else ""
    return {"promoted": True, "reason": f"{result['service']} promoted to {target} (simulated){by}", "verdict_id": result["verdict_id"]}
