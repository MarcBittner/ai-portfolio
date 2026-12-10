"""Checks run on the rendered manifests. Each failure names the object, says why, and may offer a values change."""

from __future__ import annotations

CHECKS = [
    ("api", "API versions exist"),
    ("ingress", "Ingress is picked up"),
    ("tls", "TLS certificate"),
    ("storage", "Storage binds"),
    ("security", "Pod security admits"),
    ("images", "Images can be pulled"),
    ("arch", "Images run on the CPU"),
    ("requests", "Resource requests set"),
    ("memory", "Fits on the node"),
]

REMOVED_APIS = {"autoscaling/v2beta2": (1, 26), "autoscaling/v2beta1": (1, 25), "policy/v1beta1": (1, 25)}
AMD64_ONLY = ("mcr.microsoft.com/mssql/server", "/mssql/server")


def _minor(kube: str) -> tuple[int, int]:
    major, minor = kube.split(".")[:2]
    return int(major), int(minor)


def _name(doc: dict) -> str:
    return f"{doc.get('kind', '?')}/{doc.get('metadata', {}).get('name', '?')}"


def _pods(docs: list[dict]):
    for d in docs:
        if d.get("kind") in ("Deployment", "StatefulSet", "DaemonSet", "Job"):
            spec = d["spec"]["template"]["spec"]
            yield d, spec, spec.get("containers", [])


def _claims(docs: list[dict]):
    for d in docs:
        if d.get("kind") == "PersistentVolumeClaim":
            yield _name(d), d["spec"], d["metadata"]["name"]
        for t in d.get("spec", {}).get("volumeClaimTemplates", []) if d.get("kind") == "StatefulSet" else []:
            yield f"{_name(d)} volume {t['metadata']['name']}", t["spec"], "database"


def _gi(q: str) -> float:
    q = str(q)
    for suffix, scale in (("Gi", 1.0), ("Mi", 1 / 1024)):
        if q.endswith(suffix):
            try:
                return float(q[: -len(suffix)]) * scale
            except ValueError:
                return 0.0
    return 0.0


def fail(check: str, obj: str, why: str, fix: dict | None = None, chart_change: str = "") -> dict:
    return {"check": check, "object": obj, "why": why, "fix": fix, "chart_change": chart_change}


def api(docs, p, v):
    for d in docs:
        removed = REMOVED_APIS.get(d.get("apiVersion", ""))
        if removed and _minor(p["kube"]) >= removed:
            yield fail("api", _name(d), f"{d['apiVersion']} was removed in Kubernetes {removed[0]}.{removed[1]}; this cluster runs {p['kube']}.",
                       {"autoscaling": {"enabled": False}},
                       "The template must use autoscaling/v2. Turning autoscaling off is only a workaround.")


def ingress(docs, p, v):
    for d in docs:
        if d.get("kind") == "Ingress":
            cls = d["spec"].get("ingressClassName")
            if cls not in p["ingress"]:
                yield fail("ingress", _name(d), f"No controller handles class '{cls}', so the web vault is never reachable. "
                           f"This cluster has: {', '.join(p['ingress'])}.", {"ingress": {"className": p["ingress"][0]}})


def tls(docs, p, v):
    for d in docs:
        annotations = d.get("metadata", {}).get("annotations") or {}
        if d.get("kind") == "Ingress" and not p["cert_manager"] and "cert-manager.io/cluster-issuer" in annotations:
            yield fail("tls", _name(d), "The ingress asks cert-manager for a certificate and cert-manager is not installed. "
                       "Clients refuse to sync without valid TLS. Supply the certificate secret yourself.",
                       {"tls": {"certManager": False, "secretName": "vault-tls-provided"}})


def storage(docs, p, v):
    shared = {vol["persistentVolumeClaim"]["claimName"]: d["spec"].get("replicas", 1)
              for d, spec, _ in _pods(docs) for vol in spec.get("volumes", []) if "persistentVolumeClaim" in vol}
    rwx = [n for n, modes in p["storage"].items() if "ReadWriteMany" in modes]
    for obj, spec, key in _claims(docs):
        cls, modes = spec.get("storageClassName"), spec.get("accessModes", [])
        section = "database" if key == "database" else "attachments"
        multi = shared.get(key, 1) > 1
        if multi and "ReadWriteMany" not in modes:
            fix = {"attachments": {"storageClass": rwx[0], "accessMode": "ReadWriteMany"}} if rwx else {"replicas": 1}
            if not rwx and cls not in p["storage"]:
                fix["attachments"] = {"storageClass": next(iter(p["storage"]))}
            yield fail("storage", obj, f"{shared[key]} API replicas share one volume that only one node can mount; "
                       "the second pod stays Pending and attachments go missing.", fix)
        elif cls not in p["storage"]:
            yield fail("storage", obj, f"Storage class '{cls}' does not exist here, so the claim stays Pending. "
                       f"Available: {', '.join(p['storage'])}.", {section: {"storageClass": next(iter(p["storage"]))}})
        elif any(m not in p["storage"][cls] for m in modes):
            fix = {section: {"storageClass": rwx[0]}} if rwx else {"replicas": 1, section: {"accessMode": "ReadWriteOnce"}}
            yield fail("storage", obj, f"Storage class '{cls}' does not support {', '.join(modes)}.", fix)


def security(docs, p, v):
    for d, spec, containers in _pods(docs):
        for c in containers:
            sc = c.get("securityContext") or {}
            if p["security"] == "openshift" and sc.get("runAsUser") is not None:
                yield fail("security", _name(d), f"Fixed user id {sc['runAsUser']} is outside the project's assigned range; "
                           "the pod is rejected.", {"securityContext": {"runAsUser": None}})
            if p["security"] == "restricted":
                missing = [label for label, ok in (
                    ("runAsNonRoot", sc.get("runAsNonRoot") is True and sc.get("runAsUser") != 0),
                    ("allowPrivilegeEscalation: false", sc.get("allowPrivilegeEscalation") is False),
                    ("drop ALL capabilities", "ALL" in (sc.get("capabilities") or {}).get("drop", [])),
                    ("seccompProfile", bool(sc.get("seccompProfile")))) if not ok]
                if missing:
                    yield fail("security", _name(d), f"Restricted Pod Security rejects it: missing {', '.join(missing)}.",
                               {"securityContext": {"hardened": True, "runAsNonRoot": True}})
        locked = p["security"] in ("restricted", "openshift") or p["needs_requests"]
        if locked and any("hostPath" in vol for vol in spec.get("volumes", [])):
            yield fail("security", _name(d), "Mounts a directory from the node, which this cluster forbids.", None,
                       "Remove the hostPath mount or make the component optional and off by default.")


def images(docs, p, v):
    if not p["mirror"]:
        return
    for d, _, containers in _pods(docs):
        for c in containers:
            img = c["image"]
            if img.startswith(p["mirror"] + "/"):
                continue
            if img.startswith(str(v.get("image", {}).get("registry")) + "/"):
                fix, change = {"image": {"registry": f"{p['mirror']}/vault"}}, ""
            elif "mssql" in img:
                fix, change = {"database": {"image": f"{p['mirror']}/mssql/server:2022-latest"}}, ""
            else:
                fix, change = None, "The image name is hard-coded in the template; make the registry a value."
            yield fail("images", _name(d), f"Pulls {img} from the internet; only {p['mirror']} is reachable.", fix, change)


EXTERNAL_DB = {"database": {"internal": False, "externalHost": "db.example.internal"}}


def arch(docs, p, v):
    for d, _, containers in _pods(docs):
        for c in containers:
            if p["arch"] == "arm64" and any(m in c["image"] for m in AMD64_ONLY):
                yield fail("arch", _name(d), "The SQL Server image is published for x86 only and crashes on this ARM node. "
                           "Point the stack at an external database.", EXTERNAL_DB)


def requests(docs, p, v):
    if not p["needs_requests"]:
        return
    for d, _, containers in _pods(docs):
        for c in containers:
            if not (c.get("resources") or {}).get("requests"):
                job = d["kind"] == "Job"
                yield fail("requests", _name(d), "No resource requests; this cluster fills in defaults that can starve the container "
                           "or rejects it outright.",
                           {"migration": {"resources": {"requests": {"cpu": "250m", "memory": "512Mi"}}}} if job else None,
                           "" if job else "Add a resources block to this template.")


def memory(docs, p, v):
    total = 0.0
    for d, _, containers in _pods(docs):
        if d["kind"] == "Job":
            continue
        n = d["spec"].get("replicas", 1)
        total += n * sum(_gi((c.get("resources") or {}).get("requests", {}).get("memory", "0Mi")) for c in containers)
    if total > p["node_memory_gi"]:
        fix = {"replicas": 1, "autoscaling": {"enabled": False}, **EXTERNAL_DB}
        yield fail("memory", "whole release", f"Requests add up to {total:.1f} GB; the node has {p['node_memory_gi']} GB free. "
                   "Pods stay Pending.", fix)


RUNNERS = (api, ingress, tls, storage, security, images, arch, requests, memory)


def run_all(docs: list[dict], profile: dict, values: dict) -> list[dict]:
    return [f for check in RUNNERS for f in check(docs, profile, values)]
