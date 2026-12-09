"""Spec -> the files a team would commit: manifests, alerts, cost report, runbook."""
import yaml

from kpr import cost
from kpr.checks import replicas
from kpr.spec import Spec

# (long window, short window, burn factor, severity)
BURN = (("1h", "5m", 14.4, "page"), ("6h", "30m", 6, "page"), ("3d", "6h", 1, "ticket"))


def _dump(*docs: dict) -> str:
    return yaml.safe_dump_all(docs, sort_keys=False)


def _meta(s: Spec, name: str | None = None) -> dict:
    return {"name": name or s.name, "namespace": s.team, "labels": {"app": s.name, "team": s.team}}


def alerts(s: Spec) -> str:
    budget = round((100 - s.availability) / 100, 6)

    def ratio(w):
        return (f'sum(rate(http_requests_total{{app="{s.name}",code=~"5.."}}[{w}])) / '
                f'sum(rate(http_requests_total{{app="{s.name}"}}[{w}]))')

    rules = [{
        "alert": f"ErrorBudgetBurn{long_w}",
        "expr": f"({ratio(long_w)}) > {factor} * {budget} and ({ratio(short_w)}) > {factor} * {budget}",
        "labels": {"severity": sev, "team": s.team},
        "annotations": {"summary": f"{s.name} burns its {s.availability}% budget at {factor}x", "runbook": "RUNBOOK.md"},
    } for long_w, short_w, factor, sev in BURN]
    return _dump({"apiVersion": "monitoring.coreos.com/v1", "kind": "PrometheusRule", "metadata": _meta(s),
                  "spec": {"groups": [{"name": f"{s.name}-slo", "rules": rules}]}})


def workload(s: Spec) -> str:
    n = replicas(s)
    res = {"cpu": str(s.cpu), "memory": f"{int(s.memory_gb * 1024)}Mi"}
    limits = {"memory": res["memory"]}
    if s.gpus:
        limits["nvidia.com/gpu"] = s.gpus
    container = {
        "name": s.name,
        "image": f"registry.example.internal/{s.team}/{s.name}:" + ("latest" if s.image_tag == "latest" else "GIT_SHA"),
        "ports": [{"containerPort": 8080}],
        "resources": {"requests": res, "limits": limits},
        "readinessProbe": {"httpGet": {"path": "/health", "port": 8080}},
        "securityContext": {"privileged": s.privileged, "allowPrivilegeEscalation": s.privileged,
                            "runAsNonRoot": not s.privileged, "readOnlyRootFilesystem": True,
                            "capabilities": {"drop": ["ALL"]}},
    }
    pod = {"serviceAccountName": s.name, "containers": [container], "topologySpreadConstraints": [{
        "maxSkew": 1, "topologyKey": "topology.kubernetes.io/zone", "whenUnsatisfiable": "DoNotSchedule",
        "labelSelector": {"matchLabels": {"app": s.name}}}]}
    if s.secrets != "none":
        container["envFrom"] = [{"secretRef": {"name": s.name}}]
    if s.host_path:
        pod["volumes"] = [{"name": "host", "hostPath": {"path": "/var"}}]
        container["volumeMounts"] = [{"name": "host", "mountPath": "/host"}]
    return _dump(
        {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": _meta(s), "spec": {
            "replicas": n, "selector": {"matchLabels": {"app": s.name}},
            "strategy": {"rollingUpdate": {"maxUnavailable": 0, "maxSurge": "25%"}},
            "template": {"metadata": {"labels": {"app": s.name, "team": s.team}}, "spec": pod}}},
        {"apiVersion": "v1", "kind": "Service", "metadata": _meta(s),
         "spec": {"selector": {"app": s.name}, "ports": [{"port": 80, "targetPort": 8080}]}},
        {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": _meta(s)},
        {"apiVersion": "autoscaling/v2", "kind": "HorizontalPodAutoscaler", "metadata": _meta(s), "spec": {
            "scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": s.name},
            "minReplicas": n, "maxReplicas": n * 2,
            "metrics": [{"type": "Resource", "resource": {"name": "cpu", "target": {"type": "Utilization", "averageUtilization": 65}}}]}},
        {"apiVersion": "policy/v1", "kind": "PodDisruptionBudget", "metadata": _meta(s),
         "spec": {"maxUnavailable": 1, "selector": {"matchLabels": {"app": s.name}}}},
    )


def network(s: Spec) -> str:
    source = ({"ipBlock": {"cidr": "10.0.0.0/16"}} if s.exposure == "public"
              else {"namespaceSelector": {"matchLabels": {"platform/internal": "true"}}})
    docs = [{"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": _meta(s), "spec": {
        "podSelector": {"matchLabels": {"app": s.name}}, "policyTypes": ["Ingress"],
        "ingress": [{"from": [source], "ports": [{"port": 8080}]}]}}]
    if s.exposure == "public":
        meta = _meta(s) | {"annotations": {"alb.ingress.kubernetes.io/scheme": "internet-facing",
                                           "alb.ingress.kubernetes.io/wafv2-acl-arn": "PLATFORM_WAF_ARN"}}
        docs.append({"apiVersion": "networking.k8s.io/v1", "kind": "Ingress", "metadata": meta, "spec": {
            "ingressClassName": "alb", "defaultBackend": {"service": {"name": s.name, "port": {"number": 80}}}}})
    return _dump(*docs)


def runbook(s: Spec) -> str:
    return f"""# Runbook: {s.name}

Owner: {s.team}. Target: {s.availability}% over 30 days.

1. Page means the budget is burning fast. Check the last rollout first: `kubectl -n {s.team} rollout history deploy/{s.name}`.
2. If errors started with it: `kubectl -n {s.team} rollout undo deploy/{s.name}`.
3. Pods not ready: `kubectl -n {s.team} describe pods -l app={s.name}`.
4. Saturation: `kubectl -n {s.team} get hpa {s.name}`. At max replicas, raise a capacity request.
5. Write the timeline while it is fresh.
"""


def files(s: Spec) -> dict[str, str]:
    out = {"workload.yaml": workload(s), "network.yaml": network(s), "slo-alerts.yaml": alerts(s),
           "COST.md": cost.report(s), "RUNBOOK.md": runbook(s)}
    if s.secrets == "manager":
        out["external-secret.yaml"] = _dump({
            "apiVersion": "external-secrets.io/v1beta1", "kind": "ExternalSecret", "metadata": _meta(s),
            "spec": {"secretStoreRef": {"name": "platform", "kind": "ClusterSecretStore"}, "target": {"name": s.name},
                     "dataFrom": [{"extract": {"key": f"{s.team}/{s.name}"}}]}})
    return out
