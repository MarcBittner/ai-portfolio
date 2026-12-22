"""Files each stack would carry: Terraform variables, collector, alert rules, dashboard, stack entry."""

import json

import yaml

from .fleet import SIZES

# component -> (scrape job, scrape target, alert name, PromQL, summary)
COMPONENTS = {
    "nodes": ("kube-state-metrics", "kube-state-metrics.monitoring:8080", "NodesNotReady",
              'sum(kube_node_status_condition{{condition="Ready",status!="true",cluster="{c}"}}) > {nodes_not_ready}',
              "Nodes are not Ready"),
    "cilium": ("cilium-agent", "cilium-agent.kube-system:9962", "CiliumPacketDrops",
               'sum(rate(cilium_drop_count_total{{cluster="{c}"}}[5m])) > {drop_rate}', "Cilium is dropping packets"),
    "ingress": ("ingress-nginx", "ingress-nginx-metrics.ingress:10254", "IngressErrorRatio",
                ('sum(rate(nginx_ingress_controller_requests{{status=~"5..",cluster="{c}"}}[5m])) / '
                 'sum(rate(nginx_ingress_controller_requests{{cluster="{c}"}}[5m])) * 100 > {error_ratio_pct}'),
                "Ingress 5xx ratio is high"),
    "certificates": ("cert-manager", "cert-manager.cert-manager:9402", "CertificateExpiringSoon",
                     ('min(certmanager_certificate_expiration_timestamp_seconds{{cluster="{c}"}}) - time() '
                      "< {cert_days} * 86400"), "A certificate is close to expiry"),
    "dns": ("coredns", "kube-dns.kube-system:9153", "DnsServfail",
            'sum(rate(coredns_dns_responses_total{{rcode="SERVFAIL",cluster="{c}"}}[5m])) > 1',
            "CoreDNS is returning SERVFAIL"),
    "telemetry": ("otel-collector", "localhost:8888", "CollectorExportFailing",
                  'sum(rate(otelcol_exporter_send_failed_metric_points_total{{cluster="{c}"}}[5m])) > 0',
                  "The collector cannot ship metrics"),
}


def values(eff: dict) -> dict:
    return {k: v for k, (v, _) in eff.items()}


def tfvars(c: dict, eff: dict) -> str:
    v = values(eff)
    return json.dumps({
        "cluster_name": c["name"],
        "region": c["region"],
        "environment": c["env"],
        "kubernetes_version": v["kubernetes.version"],
        "machine_type": SIZES[c["cloud"]][v["nodes.size"]],
        "disk_gb": v["nodes.disk_gb"],
        "min_nodes": v["nodes.min"],
        "max_nodes": v["nodes.max"],
    }, indent=2) + "\n"


def collector(c: dict, eff: dict) -> str:
    v = values(eff)
    jobs = [
        {"job_name": job, "scrape_interval": v["obs.scrape_interval"], "static_configs": [{"targets": [target]}]}
        for job, target, *_ in COMPONENTS.values()
        if job in v["obs.scrape"]
    ]
    return yaml.safe_dump({
        "receivers": {"prometheus": {"config": {"scrape_configs": jobs}}},
        "processors": {
            "resource": {"attributes": [{"key": "cluster", "value": c["name"], "action": "upsert"}]},
            "batch": {},
        },
        "exporters": {"prometheusremotewrite": {
            "endpoint": "${env:MIMIR_URL}",
            "external_labels": {"cluster": c["name"], "environment": c["env"]},
        }},
        "service": {"pipelines": {"metrics": {
            "receivers": ["prometheus"], "processors": ["resource", "batch"], "exporters": ["prometheusremotewrite"],
        }}},
    }, sort_keys=False)


def _expr(c: dict, v: dict, template: str) -> str:
    return template.format(c=c["name"], **{k.split(".", 1)[1]: v[k] for k in v if k.startswith("alerts.")
                                           and k != "alerts.for"})


def alert_rules(c: dict, eff: dict) -> str:
    v = values(eff)
    severity = "page" if c["env"] == "prod" else "ticket"
    rules = [
        {"alert": name, "expr": _expr(c, v, expr), "for": v["alerts.for"], "labels": {"severity": severity},
         "annotations": {"summary": f"{summary} on {c['name']}"}}
        for _, _, name, expr, summary in COMPONENTS.values()
    ]
    return yaml.safe_dump({"groups": [{"name": f"platform-{c['name']}", "rules": rules}]}, sort_keys=False, width=200)


def dashboard(c: dict, eff: dict) -> str:
    v = values(eff)
    panels = [
        {"id": i, "type": "timeseries", "title": component,
         "gridPos": {"x": (i % 2) * 12, "y": (i // 2) * 8, "w": 12, "h": 8},
         "targets": [{"expr": _expr(c, v, expr).rsplit(" > ", 1)[0].rsplit(" < ", 1)[0]}]}
        for i, (component, (_, _, _, expr, _)) in enumerate(COMPONENTS.items())
    ]
    return json.dumps({"title": f"Platform: {c['name']}", "uid": c["name"], "panels": panels}, indent=2) + "\n"


def stack(c: dict, eff: dict) -> str:
    return yaml.safe_dump({"stacks": {c["name"]: {
        "project_root": f"terraform/{c['cloud']}",
        "labels": [f"env:{c['env']}", f"region:{c['region']}"],
        "autodeploy": c["env"] != "prod",
        "environment": {"TF_CLI_ARGS_plan": f"-var-file=stacks/{c['name']}.tfvars.json"},
    }}}, sort_keys=False)


FILES = {
    "stack.tfvars.json": tfvars,
    "alert-rules.yaml": alert_rules,
    "otel-collector.yaml": collector,
    "grafana-dashboard.json": dashboard,
    "spacelift-stack.yaml": stack,
}
