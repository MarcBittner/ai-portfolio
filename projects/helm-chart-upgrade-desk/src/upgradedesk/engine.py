"""Render a chart upgrade with the real helm binary and check what the cluster would reject or silently change."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

CHARTS = Path(os.environ.get("CHARTS_DIR") or Path(__file__).resolve().parents[2] / "charts")
ENVS = ("dev", "staging", "prod")
GKE_VERSIONS = ("1.21", "1.24", "1.27", "1.30")
MAX_VALUES_BYTES = 8_000

APPS = {
    "message-broker": {"title": "Message broker (RabbitMQ)", "current": "11.4.0", "target": "14.0.0"},
    "log-search": {"title": "Log search (Elasticsearch)", "current": "7.3.0", "target": "8.5.1"},
    "session-cache": {"title": "Session cache (Redis)", "current": "18.1.0", "target": "19.0.0"},
}

# (apiVersion, kind) -> Kubernetes minor that stopped serving it
REMOVED = {
    ("networking.k8s.io/v1beta1", "Ingress"): ("1.22", "networking.k8s.io/v1"),
    ("policy/v1beta1", "PodDisruptionBudget"): ("1.25", "policy/v1"),
    ("autoscaling/v2beta2", "HorizontalPodAutoscaler"): ("1.26", "autoscaling/v2"),
}

# app version the vendor requires before the target can be installed
STEPPING = {"message-broker": "3.12", "log-search": "7.17"}

IMMUTABLE = ("serviceName", "selector", "podManagementPolicy", "volumeClaimTemplates")


class InputError(ValueError):
    pass


@dataclass
class Finding:
    level: str  # block | warn
    code: str
    title: str
    detail: str
    fix: str


def _version(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in v.split(".")[:2])


def default_values(app: str, env: str) -> str:
    return (CHARTS / app / "env" / f"{env}.yaml").read_text()


def parse_values(text: str) -> dict:
    if len(text.encode()) > MAX_VALUES_BYTES:
        raise InputError(f"values file is over {MAX_VALUES_BYTES} bytes")
    if "&" in text or "*" in text:
        raise InputError("YAML anchors and aliases are not accepted here")
    try:
        data = yaml.safe_load(text) or {}
    except yaml.YAMLError as exc:
        raise InputError(f"values file is not valid YAML: {str(exc).splitlines()[0]}") from exc
    if not isinstance(data, dict):
        raise InputError("values file must be a mapping of keys to values")
    return data


def helm_template(app: str, version: str, values: dict) -> list[dict]:
    helm = os.environ.get("HELM_BIN") or shutil.which("helm")
    if not helm:
        raise RuntimeError("helm binary not found")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "values.yaml"
        path.write_text(yaml.safe_dump(values))
        run = subprocess.run(
            [helm, "template", app, str(CHARTS / app / version), "-f", str(path)],
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
            env={"PATH": os.environ.get("PATH", ""), "HOME": tmp},
        )
    if run.returncode:
        lines = run.stderr.strip().splitlines()
        raise InputError("helm could not render these values: " + (lines[0] if lines else "unknown error"))
    return [d for d in yaml.safe_load_all(run.stdout) if d]


def _leaves(data: dict, prefix: str = "") -> list[str]:
    out = []
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict) and value:
            out += _leaves(value, path + ".")
        else:
            out.append(path)
    return out


def _known(path: str, defaults: dict) -> bool:
    node = defaults
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def _new_home(path: str, defaults: dict) -> str | None:
    matches = [p for p in _leaves(defaults) if p.endswith("." + path)]
    return matches[0] if len(matches) == 1 else None


def _by_kind(docs: list[dict]) -> dict[tuple[str, str], dict]:
    return {(d["kind"], d["metadata"]["name"]): d for d in docs}


def _container(doc: dict) -> dict:
    return doc["spec"]["template"]["spec"]["containers"][0]


def preflight(app: str, env: str, values_text: str, gke: str, planned: tuple[str, ...] = ()) -> dict:
    if app not in APPS:
        raise InputError("unknown application")
    if env not in ENVS:
        raise InputError("unknown environment")
    if gke not in GKE_VERSIONS:
        raise InputError("unknown GKE version")
    meta = APPS[app]
    values = parse_values(values_text)
    # what runs today comes from the committed values file, not from the edited one
    old = helm_template(app, meta["current"], parse_values(default_values(app, env)))
    new = helm_template(app, meta["target"], values)
    defaults = yaml.safe_load((CHARTS / app / meta["target"] / "values.yaml").read_text())
    findings: list[Finding] = []

    for path in _leaves(values):
        if _known(path, defaults):
            continue
        home = _new_home(path, defaults)
        move = f"Move it to `{home}`." if home else "Remove it or find its replacement in the new chart."
        findings.append(Finding(
            "block", "value-ignored", f"`{path}` is ignored by chart {meta['target']}",
            "Helm does not complain about unknown keys, so the chart default would be used instead.", move))

    for doc in new:
        removed = REMOVED.get((doc["apiVersion"], doc["kind"]))
        if removed and _version(gke) >= _version(removed[0]):
            findings.append(Finding(
                "block", "api-removed", f"{doc['kind']} uses {doc['apiVersion']}",
                f"GKE {removed[0]} stopped serving it, so the sync to GKE {gke} fails.", f"Needs {removed[1]}."))
    for doc in old:
        removed = REMOVED.get((doc["apiVersion"], doc["kind"]))
        if removed and _version(gke) >= _version(removed[0]):
            findings.append(Finding(
                "warn", "live-api-removed", f"Installed {doc['kind']} still uses {doc['apiVersion']}",
                f"GKE {gke} no longer serves it. The upgrade moves it to {removed[1]}.",
                "Upgrade this release before the cluster is upgraded again."))

    before, after = _by_kind(old), _by_kind(new)
    changes = []
    for key in sorted(set(before) | set(after)):
        a, b = before.get(key), after.get(key)
        kind, name = key
        if a != b:
            changes.append({
                "kind": kind, "name": name,
                "before": yaml.safe_dump(a, sort_keys=False) if a else "",
                "after": yaml.safe_dump(b, sort_keys=False) if b else "",
            })
        if not (a and b):
            continue
        if kind == "StatefulSet":
            stuck = [f for f in IMMUTABLE if a["spec"].get(f) != b["spec"].get(f)]
            if stuck:
                findings.append(Finding(
                    "block", "immutable", f"StatefulSet {name}: {', '.join(stuck)} would change",
                    "Kubernetes forbids editing these fields, so ArgoCD reports SyncFailed.",
                    "Delete the StatefulSet with `--cascade=orphan` (pods and disks stay), then sync."))
        if kind in ("StatefulSet", "Deployment"):
            olda, newa = _container(a).get("args"), _container(b).get("args")
            if olda != newa:
                findings.append(Finding(
                    "warn", "args-changed", f"{kind} {name} starts with different arguments",
                    f"Before: {' '.join(olda or [])}. After: {' '.join(newa or [])}.",
                    "Set the value explicitly if the old behaviour must stay."))

    needed = STEPPING.get(app)
    if needed:
        have = helm_appversion(app, meta["current"])
        if _version(have) < _version(needed):
            findings.append(Finding(
                "warn", "stepping", f"App version jumps from {have} to {helm_appversion(app, meta['target'])}",
                f"The vendor upgrade path goes through {needed} first.",
                f"Run {needed} in this environment before syncing the new chart."))

    for f in findings:
        if f.code == "immutable" and "immutable" in planned:
            f.level = "planned"

    blockers = sum(f.level == "block" for f in findings)
    return {
        "app": app, "env": env, "gke": gke,
        "current": meta["current"], "target": meta["target"],
        "findings": [asdict(f) for f in findings],
        "blockers": blockers,
        "changes": changes,
    }


def helm_appversion(app: str, version: str) -> str:
    return yaml.safe_load((CHARTS / app / version / "Chart.yaml").read_text())["appVersion"]


def move_ignored_values(app: str, values_text: str) -> str:
    """Rewrite keys the target chart renamed, keeping what the user set."""
    values = parse_values(values_text)
    defaults = yaml.safe_load((CHARTS / app / APPS[app]["target"] / "values.yaml").read_text())
    for path in _leaves(values):
        home = None if _known(path, defaults) else _new_home(path, defaults)
        if not home:
            continue
        value = _pop(values, path.split("."))
        node = values
        *parents, leaf = home.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return yaml.safe_dump(values, sort_keys=False)


def _pop(values: dict, parts: list[str]):
    if len(parts) == 1:
        return values.pop(parts[0])
    value = _pop(values[parts[0]], parts[1:])
    if not values[parts[0]]:
        del values[parts[0]]
    return value


def application_manifest(app: str, env: str, values: dict) -> str:
    spec = {
        "apiVersion": "argoproj.io/v1alpha1",
        "kind": "Application",
        "metadata": {"name": f"{app}-{env}", "namespace": "argocd"},
        "spec": {
            "project": "platform",
            "source": {
                "repoURL": "https://charts.example.internal",
                "chart": app,
                "targetRevision": APPS[app]["target"],
                "helm": {"releaseName": app, "valuesObject": values},
            },
            "destination": {"server": "https://kubernetes.default.svc", "namespace": f"{app}-{env}"},
            "syncPolicy": {"syncOptions": ["CreateNamespace=true"]},
        },
    }
    return yaml.safe_dump(spec, sort_keys=False)


def runbook(report: dict) -> str:
    app, env = report["app"], report["env"]
    ns = f"{app}-{env}"
    steps = []
    if env == "prod":
        steps.append("Tell the on-call engineer and open the change window.")
    for f in report["findings"]:
        if f["code"] == "stepping":
            steps.append(f["fix"])
    if app != "session-cache":
        steps.append("Take a backup (volume snapshot) and check that it restores.")
    if any(f["code"] == "immutable" for f in report["findings"]):
        steps.append(f"`kubectl -n {ns} delete statefulset {app} --cascade=orphan` (pods and disks stay).")
    steps.append(f"Commit the {env} values file and set targetRevision to {report['target']}.")
    steps.append(f"`argocd app diff {ns}`, then `argocd app sync {ns}`.")
    steps.append(f"`argocd app wait {ns} --health --timeout 600`; check that every pod is Ready.")
    steps.append(f"If it is not healthy: revert the commit (back to chart {report['current']}) and sync again.")
    head = f"# Upgrade {app} in {env}: chart {report['current']} to {report['target']} (GKE {report['gke']})\n\n"
    return head + "".join(f"{i}. {s}\n" for i, s in enumerate(steps, 1))
