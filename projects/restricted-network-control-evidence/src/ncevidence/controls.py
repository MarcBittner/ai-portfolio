"""Controls that read the rendered files and cite the lines that satisfy or break them."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass

import yaml

from .render import ENVIRONMENTS, Environment


@dataclass(frozen=True)
class Control:
    id: str
    title: str
    question: str
    how: str
    check: Callable


def _docs(files: dict[str, str]) -> list[tuple[str, dict]]:
    return [(name, d) for name, text in files.items() for d in yaml.safe_load_all(text) if isinstance(d, dict)]


def _kind(files, kind: str) -> list[tuple[str, dict]]:
    return [(n, d) for n, d in _docs(files) if d.get("kind") == kind]


def _cite(files: dict[str, str], filename: str, pattern: str) -> list[dict]:
    lines = files.get(filename, "").splitlines()
    return [{"file": filename, "line": i + 1, "text": line.strip()} for i, line in enumerate(lines) if re.search(pattern, line)][:6]


def _containers(files):
    for filename, dep in _kind(files, "Deployment"):
        for c in dep["spec"]["template"]["spec"]["containers"]:
            yield filename, c


def boundary(files, env: Environment):
    problems = []
    policies = _kind(files, "NetworkPolicy")
    if not any(d["spec"].get("podSelector") == {} and set(d["spec"].get("policyTypes", [])) == {"Ingress", "Egress"}
               and not d["spec"].get("ingress") and not d["spec"].get("egress") for _, d in policies):
        problems.append("there is no default-deny policy covering both directions")
    for _, d in policies:
        for rule in d["spec"].get("egress", []):
            peers = rule.get("to") or []
            if not peers or any("ipBlock" in p for p in peers):
                problems.append(f"policy {d['metadata']['name']} opens egress to addresses outside the cluster")
            names = [p.get("namespaceSelector", {}).get("matchLabels", {}).get("kubernetes.io/metadata.name") for p in peers]
            if "egress-gateway" in names and not env.outside_egress:
                problems.append(f"policy {d['metadata']['name']} reaches the egress gateway, which {env.title} does not allow")
    return problems, _cite(files, "network-policy.yaml", r"name: default-deny|podSelector: \{\}|ipBlock|cidr|egress-gateway|- Egress")


def least_privilege(files, env: Environment):
    problems = []
    for _, c in _containers(files):
        sc = c.get("securityContext", {})
        if not (sc.get("runAsNonRoot") and sc.get("allowPrivilegeEscalation") is False and "ALL" in sc.get("capabilities", {}).get("drop", [])):
            problems.append(f"container {c['name']} can run as root or keep capabilities")
        if sc.get("privileged"):
            problems.append(f"container {c['name']} is privileged")
    for kind in ("Role", "ClusterRole", "ClusterRoleBinding"):
        for _, role in _kind(files, kind):
            if kind != "Role":
                problems.append(f"{kind} {role['metadata']['name']} grants rights across the whole cluster")
            for rule in role.get("rules", []):
                if "*" in rule.get("verbs", []) + rule.get("resources", []) + rule.get("apiGroups", []):
                    problems.append(f"{kind} {role['metadata']['name']} uses a wildcard")
    cites = _cite(files, "deployment.yaml", r"runAsNonRoot|allowPrivilegeEscalation|privileged|- ALL|automountServiceAccountToken")
    return problems, cites[:4] + _cite(files, "access.yaml", r"kind: |'\*'|resourceNames|verbs")[:4]


def image_integrity(files, env: Environment):
    problems = []
    for _, c in _containers(files):
        if "@sha256:" not in c["image"]:
            problems.append(f"container {c['name']} uses a tag, so the image can change under the same name")
        if not c["image"].startswith(env.registry + "/"):
            problems.append(f"container {c['name']} pulls from outside {env.registry}")
    return problems, _cite(files, "deployment.yaml", r"image: ")


def secrets(files, env: Environment):
    problems = []
    for _, c in _containers(files):
        for var in c.get("env", []):
            if re.search(r"PASSWORD|TOKEN|KEY|SECRET", var["name"]) and "value" in var:
                problems.append(f"container {c['name']} has {var['name']} written in the file")
    stores = [d["spec"]["secretStoreRef"]["name"] for _, d in _kind(files, "ExternalSecret")]
    if stores != [env.secret_store]:
        problems.append(f"secrets do not come from {env.secret_store}")
    return problems, _cite(files, "deployment.yaml", r"_PASSWORD|secretKeyRef|value: ")[:3] + _cite(files, "secrets.yaml", r"kind: |name: |key: ")[:4]


def change_control(files, env: Environment):
    problems = []
    apps = _kind(files, "Application")
    if not apps:
        problems.append("nothing keeps the cluster in step with Git")
    for _, app in apps:
        revision = str(app["spec"]["source"].get("targetRevision", ""))
        if not re.fullmatch(r"v\d+\.\d+\.\d+", revision):
            problems.append(f"the cluster follows '{revision}', not a release tag")
        automated = app["spec"].get("syncPolicy", {}).get("automated")
        if env.sync == "automated" and not (automated and automated.get("selfHeal")):
            problems.append("hand edits to the cluster are not reverted")
        if env.sync == "manual" and automated:
            problems.append("this environment requires a person to start each sync")
    return problems, _cite(files, "argocd-application.yaml", r"targetRevision|syncPolicy|automated|selfHeal|syncOptions|path: ")


def zero_downtime(files, env: Environment):
    problems = []
    for _, dep in _kind(files, "Deployment"):
        if dep["spec"].get("replicas", 1) < 2:
            problems.append("one replica: any restart is an outage")
        if dep["spec"].get("strategy", {}).get("rollingUpdate", {}).get("maxUnavailable") != 0:
            problems.append("an upgrade may take pods down before new ones are ready")
    return problems, _cite(files, "deployment.yaml", r"replicas|maxUnavailable|maxSurge")


CONTROLS = (
    Control("SC-7", "Boundary protection", "How do you stop the application from reaching the internet?",
            "Every pod starts with all traffic denied. Only name lookup, the database and, where the environment permits it, an egress gateway are opened.", boundary),
    Control("AC-6", "Least privilege", "What could an attacker do from inside one of your containers?",
            "Containers run as a normal user with every Linux capability dropped, and the service account may read one named config object.", least_privilege),
    Control("SI-7", "Image integrity", "How do you know the image running is the one you reviewed?",
            "Images are named by content digest and pulled only from the registry belonging to that environment.", image_integrity),
    Control("IA-5", "Secret handling", "Where is the database password and who can read it?",
            "No secret is written in a file. The cluster fetches it from that environment's secret store at run time.", secrets),
    Control("CM-3", "Change control", "How does a change reach production, and how do you notice a hand edit?",
            "The cluster follows a release tag in Git. Connected environments revert hand edits; the isolated one waits for a person to sync.", change_control),
    Control("CP-10", "Upgrade without downtime", "Does an upgrade take the service down?",
            "At least two replicas run, and no old pod stops before its replacement is ready.", zero_downtime),
)
BY_ID = {c.id: c for c in CONTROLS}


def bundle_hash(files: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def report(env_id: str, files: dict[str, str]) -> dict:
    env = ENVIRONMENTS[env_id]
    rows = []
    for c in CONTROLS:
        try:
            problems, evidence = c.check(files, env)
        except (yaml.YAMLError, KeyError, TypeError, AttributeError) as err:
            problems, evidence = [f"the files could not be read ({type(err).__name__})"], []
        rows.append({"id": c.id, "title": c.title, "question": c.question, "how": c.how,
                     "result": "fail" if problems else "pass", "problems": sorted(set(problems)), "evidence": evidence})
    failed = [r["id"] for r in rows if r["result"] == "fail"]
    return {"environment": env.id, "title": env.title, "controls": rows, "failed": failed,
            "deploy": "blocked" if failed else "allowed", "files_sha256": bundle_hash(files)}
