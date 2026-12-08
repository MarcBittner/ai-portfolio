"""A small model of one Helm chart: defaults, a renderer, a linter and checks against recorded cluster state.

The chart is fictional. The renderer produces the fields the checks need, not full Kubernetes manifests.
"""

from __future__ import annotations

import copy
import difflib
import ipaddress
import math
import re

import yaml

CHART = {"name": "access-proxy", "version": "3.2.1"}

DEFAULTS = {
    "replicas": 2,
    "image": {"repository": "", "tag": "3.2.1", "pullSecret": ""},
    "service": {"port": 443, "targetPort": 3080},
    "probes": {"readinessPort": 3080},
    "resources": {"requests": {"cpu": "250m", "memory": "256Mi"}, "limits": {"cpu": "1", "memory": "512Mi"}},
    "persistence": {"enabled": False, "size": "10Gi", "storageClass": ""},
    "ingress": {"enabled": False, "className": "", "host": "", "tlsSecret": ""},
    "networkPolicy": {"enabled": False, "egress": []},
    "rbac": {"create": True},
    "autoscaling": {"enabled": False, "maxReplicas": 6},
    "auth": {"address": "auth.internal:3025"},
}

LEAF = None
SCHEMA = {
    "replicas": LEAF,
    "image": {"repository": LEAF, "tag": LEAF, "pullSecret": LEAF},
    "service": {"port": LEAF, "targetPort": LEAF},
    "probes": {"readinessPort": LEAF},
    "resources": {"requests": {"cpu": LEAF, "memory": LEAF}, "limits": {"cpu": LEAF, "memory": LEAF}},
    "persistence": {"enabled": LEAF, "size": LEAF, "storageClass": LEAF},
    "ingress": {"enabled": LEAF, "className": LEAF, "host": LEAF, "tlsSecret": LEAF},
    "networkPolicy": {"enabled": LEAF, "egress": LEAF},
    "rbac": {"create": LEAF},
    "autoscaling": {"enabled": LEAF, "maxReplicas": LEAF},
    "auth": {"address": LEAF},
}


def merged_over(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        out[k] = merged_over(out.get(k, {}), v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def merged(user: dict) -> dict:
    return merged_over(DEFAULTS, user)


def cpu_m(s) -> int:
    s = str(s)
    return int(float(s[:-1])) if s.endswith("m") else int(float(s) * 1000)


def mem_mi(s) -> int:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(Mi|Gi|Ki)?", str(s))
    if not m:
        raise ValueError(f"bad quantity {s!r}")
    n, unit = float(m.group(1)), m.group(2) or "Mi"
    return int(n * {"Ki": 1 / 1024, "Mi": 1, "Gi": 1024}[unit])


def dump(values: dict) -> str:
    return yaml.safe_dump(values, sort_keys=False, default_flow_style=False)


def diff(old: dict, new: dict) -> str:
    return "".join(difflib.unified_diff(dump(old).splitlines(True), dump(new).splitlines(True), "values.yaml", "values.patched.yaml"))


def apply_ops(values: dict, ops: list[dict]) -> dict:
    out = copy.deepcopy(values)
    for op in ops:
        if op["op"] == "rename":
            if op["path"] in out:
                out[op["to"]] = out.pop(op["path"])
            continue
        *head, last = op["path"].split(".")
        node = out
        for k in head:
            node = node.setdefault(k, {})
        node[last] = op["value"]
    return out


def render(user: dict) -> list[dict]:
    v = merged(user)
    out = [{"kind": "Deployment", "apiVersion": "apps/v1", "replicas": v["replicas"], "image": f"{v['image']['repository']}:{v['image']['tag']}",
            "pullSecrets": [v["image"]["pullSecret"]] if v["image"]["pullSecret"] else [], "containerPort": v["service"]["targetPort"],
            "readinessPort": v["probes"]["readinessPort"], "resources": v["resources"],
            "serviceAccount": "proxy" if v["rbac"]["create"] else "default", "claim": "data-proxy" if v["persistence"]["enabled"] else ""},
           {"kind": "Service", "apiVersion": "v1", "port": v["service"]["port"], "targetPort": v["service"]["targetPort"]}]
    if v["persistence"]["enabled"]:
        out.append({"kind": "PersistentVolumeClaim", "apiVersion": "v1", "storageClass": v["persistence"]["storageClass"], "size": v["persistence"]["size"]})
    if v["ingress"]["enabled"]:
        out.append({"kind": "Ingress", "apiVersion": "networking.k8s.io/v1", "className": v["ingress"]["className"], "host": v["ingress"]["host"],
                    "tlsSecret": v["ingress"]["tlsSecret"]})
    if v["networkPolicy"]["enabled"]:
        out.append({"kind": "NetworkPolicy", "apiVersion": "networking.k8s.io/v1", "egress": v["networkPolicy"]["egress"]})
    if v["rbac"]["create"]:
        out.append({"kind": "Role", "apiVersion": "rbac.authorization.k8s.io/v1", "rules": ["secrets:get", "pods:list"]})
    if v["autoscaling"]["enabled"]:
        out.append({"kind": "HorizontalPodAutoscaler", "apiVersion": "autoscaling/v2", "min_minor": 23, "maxReplicas": v["autoscaling"]["maxReplicas"]})
    return out


def unknown_keys(user: dict, schema: dict = SCHEMA, prefix: str = "") -> list[tuple[str, str | None]]:
    bad = []
    for k, v in (user or {}).items():
        path = f"{prefix}{k}"
        if k not in schema:
            near = difflib.get_close_matches(k, list(schema), n=1, cutoff=0.7)
            bad.append((path, f"{prefix}{near[0]}" if near else None))
        elif isinstance(schema[k], dict) and isinstance(v, dict):
            bad += unknown_keys(v, schema[k], path + ".")
    return bad


def _issue(cause, check, detail, evidence, fix=None, owner="fde", escalate=""):
    return {"cause": cause, "check": check, "detail": detail, "evidence": evidence, "fix": fix, "owner": owner, "escalate": escalate}


def _set(path, value, text):
    return {"ops": [{"op": "set", "path": path, "value": value}], "text": text}


def checks(user: dict, cluster: dict) -> tuple[list[dict], list[dict]]:
    """Run every rule. Returns (rule rows, issues). Each rule yields exactly one row so the UI can show passes too."""
    v, man = merged(user), render(user)
    dep = man[0]
    rows: list[dict] = []
    issues: list[dict] = []

    def rule(name: str, found: list[dict], ok_detail: str) -> None:
        rows.append({"name": name, "ok": not found, "detail": found[0]["detail"] if found else ok_detail})
        issues.extend(found)

    typos = []
    for path, near in unknown_keys(user):
        ev = [f"values: key `{path}` is not in the chart schema"]
        typos.append(_issue("values_key_typo", "schema keys", f"unknown key `{path}`" + (f", did you mean `{near}`?" if near else ""), ev,
                            {"ops": [{"op": "rename", "path": path, "to": near}], "text": f"rename `{path}` to `{near}`"} if near and "." not in path else None))
    rule("schema keys", typos, "every key is in the chart schema")

    rule("probe port", [_issue("probe_port_mismatch", "probe port", f"readiness probe checks :{dep['readinessPort']} but the container listens on :{dep['containerPort']}",
                               [f"values: probes.readinessPort = {dep['readinessPort']}", f"values: service.targetPort = {dep['containerPort']}"],
                               _set("probes.readinessPort", dep["containerPort"], f"point the readiness probe at :{dep['containerPort']}"))]
         if dep["readinessPort"] != dep["containerPort"] else [], "probe port matches the container port")

    r = dep["resources"]
    rule("requests within limits", [_issue("requests_exceed_limits", "requests within limits", "memory or cpu request is larger than its limit",
                                           [f"values: resources.requests = {r['requests']}", f"values: resources.limits = {r['limits']}"],
                                           {"ops": [{"op": "set", "path": "resources.requests", "value": {"cpu": r["limits"]["cpu"], "memory": r["limits"]["memory"]}}],
                                            "text": "lower the requests to the limits"})]
         if cpu_m(r["requests"]["cpu"]) > cpu_m(r["limits"]["cpu"]) or mem_mi(r["requests"]["memory"]) > mem_mi(r["limits"]["memory"]) else [],
         "requests do not exceed limits")

    host = dep["image"].split("/")[0]
    secrets = cluster["secrets"]
    want = cluster["registry_secrets"].get(host, "")
    pull = v["image"]["pullSecret"]
    bad_pull = host in cluster["private_registries"] and (not pull or pull not in secrets)
    rule("image pull", [_issue("image_pull_unauthorized", "image pull",
                               f"registry {host} is private and the pull secret " + (f"`{pull}` does not exist in the namespace" if pull else "is not set"),
                               [f"values: image.pullSecret = {pull!r}", f"cluster: private registries = {', '.join(cluster['private_registries'])}",
                                f"cluster: secrets = {', '.join(sorted(secrets))}"],
                               _set("image.pullSecret", want, f"use the existing registry secret `{want}`") if want else None,
                               "fde" if want else "customer")] if bad_pull else [], f"{host} is reachable with the configured secret")

    sc = v["persistence"]["storageClass"] or cluster["default_storage_class"]
    rule("storage class", [_issue("storage_class_missing", "storage class",
                                  f"storage class `{sc or '(none)'}` does not exist, the volume claim stays Pending",
                                  [f"values: persistence.storageClass = {v['persistence']['storageClass']!r}", f"cluster: storage classes = {', '.join(cluster['storage_classes'])}"],
                                  _set("persistence.storageClass", cluster["default_storage_class"], f"use the cluster default `{cluster['default_storage_class']}`")
                                  if cluster["default_storage_class"] else None)]
         if v["persistence"]["enabled"] and sc not in cluster["storage_classes"] else [], "volume claim can bind")

    ing = next((m for m in man if m["kind"] == "Ingress"), None)
    cls_bad = bool(ing) and ing["className"] not in cluster["ingress_classes"]
    only = cluster["ingress_classes"][0] if len(cluster["ingress_classes"]) == 1 else ""
    rule("ingress class", [_issue("ingress_class_missing", "ingress class", f"ingress class `{ing['className']}` is not installed",
                                  [f"values: ingress.className = {ing['className']!r}", f"cluster: ingress classes = {', '.join(cluster['ingress_classes'])}"],
                                  _set("ingress.className", only, f"use the only installed class `{only}`") if only else None, "fde" if only else "customer")]
         if cls_bad else [], "ingress class is installed")

    cert = next((n for n, s in secrets.items() if s["type"] == "tls" and ing and ing["host"] in s.get("hosts", [])), "") if ing else ""
    tls_bad = bool(ing) and (ing["tlsSecret"] not in secrets or secrets[ing["tlsSecret"]]["type"] != "tls")
    rule("ingress certificate", [_issue("ingress_tls_missing", "ingress certificate", f"TLS secret `{ing['tlsSecret']}` for {ing['host']} is not in the namespace",
                                        [f"values: ingress.tlsSecret = {ing['tlsSecret']!r}", f"cluster: TLS secrets = {', '.join(n for n, s in secrets.items() if s['type'] == 'tls') or 'none'}"],
                                        _set("ingress.tlsSecret", cert, f"use the existing certificate `{cert}`") if cert else None,
                                        "fde" if cert else "customer")] if tls_bad else [], "certificate secret exists and covers the host")

    peak = cluster["observed_peak_mem_mi"]
    need = math.ceil(peak * 1.25 / 64) * 64
    lim = mem_mi(r["limits"]["memory"])
    rule("memory headroom", [_issue("memory_limit_too_low", "memory headroom", f"memory limit {lim}Mi is below the {peak}Mi the workload peaks at, it is OOM-killed",
                                    [f"values: resources.limits.memory = {r['limits']['memory']}", f"cluster: observed peak memory = {peak}Mi (14 days)"],
                                    _set("resources.limits.memory", f"{need}Mi", f"raise the memory limit to {need}Mi (peak plus 25%)"))]
         if lim < peak * 1.1 else [], f"limit {lim}Mi is above the observed peak {peak}Mi")

    free_cpu = max(n["cpu_m"] for n in cluster["nodes"])
    free_mem = max(n["mem_mi"] for n in cluster["nodes"])
    rc, rm = cpu_m(r["requests"]["cpu"]), mem_mi(r["requests"]["memory"])
    rule("schedulable", [_issue("unschedulable_requests", "schedulable", f"requests {rc}m / {rm}Mi do not fit the largest free node ({free_cpu}m / {free_mem}Mi)",
                                [f"values: resources.requests = {r['requests']}", f"cluster: largest free node = {free_cpu}m cpu, {free_mem}Mi memory"],
                                {"ops": [{"op": "set", "path": "resources.requests", "value": {"cpu": f"{min(rc, free_cpu // 2)}m", "memory": f"{min(rm, free_mem // 2)}Mi"}}],
                                 "text": "halve the largest free node into the requests"})]
         if rc > free_cpu or rm > free_mem else [], "requests fit a node")

    svc = cluster["services"].get(v["auth"]["address"].split(":")[0], {})
    egress = v["networkPolicy"]["egress"]
    covered = v["networkPolicy"]["enabled"] and any(
        svc and ipaddress.ip_address(svc["ip"]) in ipaddress.ip_network(e["cidr"]) and int(e["port"]) == svc["port"] for e in egress)
    rule("egress to auth", [_issue("egress_blocked", "egress to auth", f"namespace denies egress by default and nothing allows {svc['ip']}:{svc['port']}",
                                   [f"values: networkPolicy.enabled = {v['networkPolicy']['enabled']}, egress = {egress}", f"cluster: {v['auth']['address']} = {svc['ip']}:{svc['port']}"],
                                   {"ops": [{"op": "set", "path": "networkPolicy", "value": {"enabled": True, "egress": [*egress, {"cidr": f"{svc['ip']}/32", "port": svc["port"]}]}}],
                                    "text": f"allow egress to {svc['ip']}/32 port {svc['port']}"})]
         if cluster["default_deny_egress"] and svc and not covered else [], "egress to the auth service is allowed")

    rule("rbac", [_issue("rbac_missing", "rbac", "service account can not read secrets: the chart's Role is switched off and none exists",
                         ["values: rbac.create = false", "cluster: no existing Role for the service account"], _set("rbac.create", True, "turn rbac.create on"))]
         if not v["rbac"]["create"] and not cluster["preexisting_role"] else [], "service account has a Role")

    old = [m for m in man if m.get("min_minor", 0) > cluster["kube_minor"]]
    rule("api versions", [_issue("cluster_incompatible", "api versions",
                                 f"{m['kind']} {m['apiVersion']} needs Kubernetes 1.{m['min_minor']}, the cluster is 1.{cluster['kube_minor']}",
                                 [f"values: autoscaling.enabled = true renders {m['apiVersion']}", f"cluster: Kubernetes 1.{cluster['kube_minor']}"],
                                 _set("autoscaling.enabled", False, "turn the autoscaler off (workaround) until the chart can emit autoscaling/v2beta2 or the cluster is upgraded"),
                                 "fde", "product") for m in old[:1]], "every rendered API version exists on this cluster")
    return rows, issues
