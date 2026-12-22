"""The files a reviewer would see in the pull request."""

from __future__ import annotations

import json

import yaml

from .engine import effective
from .fleet import Cluster


def collector_config(layers: dict, c: Cluster) -> str:
    cfg = effective(layers, c)
    jobs = [j for j, (on, _) in cfg["scrape"].items() if on]
    relabel: list[dict] = []
    if cfg["drop"]:
        # RE2 has no lookahead, so kept metrics are marked first and the drop rules skip marked series.
        if cfg["keep"]:
            relabel.append({"source_labels": ["__name__"], "regex": "|".join(sorted(cfg["keep"])),
                            "target_label": "__tmp_keep", "replacement": "true"})
        relabel += [{"source_labels": ["__tmp_keep", "__name__"], "regex": f";(?:{regex})", "action": "drop"}
                    for regex, _ in cfg["drop"].values()]
    scrape = [
        {"job_name": job, "sample_limit": cfg["sample_limit"][0], "kubernetes_sd_configs": [{"role": "endpoints"}],
         **({"metric_relabel_configs": relabel} if relabel else {})}
        for job in jobs
    ]
    return yaml.safe_dump({
        "receivers": {"prometheus": {"config": {"scrape_configs": scrape}}},
        "processors": {"batch": {}},
        "exporters": {"prometheusremotewrite": {
            "endpoint": "https://mimir.internal/api/v1/push",
            "headers": {"X-Scope-OrgID": cfg["tenant"][0]},
            "external_labels": {"cluster": c.name, "env": c.env, "region": c.region},
        }},
        "service": {"pipelines": {"metrics": {
            "receivers": ["prometheus"], "processors": ["batch"], "exporters": ["prometheusremotewrite"]}}},
    }, sort_keys=False)


GUARDS = """
# Mimir allows 20 rules in a group by default, so each alert's guards are split by twenty clusters.
locals {
  chunks = chunklist(local.clusters, 20)
  guards = {
    for p in setproduct(keys(local.metrics), range(length(local.chunks))) :
    "${p[0]}-${p[1]}" => { alert = p[0], clusters = local.chunks[p[1]] }
  }
}

resource "mimir_rule_group_alerting" "blind" {
  for_each  = local.guards
  name      = "blind-${each.key}"
  namespace = "platform"
  dynamic "rule" {
    for_each = each.value.clusters
    content {
      alert  = "${each.value.alert}Blind"
      expr   = "absent_over_time(${local.metrics[each.value.alert]}{cluster=\\"${rule.value}\\"}[15m])"
      labels = { severity = "ticket", cluster = rule.value }
    }
  }
}
"""


def rule_terraform(rules: dict, names: list[str]) -> str:
    """Each alert gets one guard per cluster in the inventory, so a metric that never arrives raises its own alert."""
    listed = "".join(f'    "{n}",\n' for n in names)
    width = max(len(r["name"]) for r in rules["rules"])
    metrics = "".join(f'    {r["name"].ljust(width)} = "{r["metric"]}"\n' for r in rules["rules"])
    blocks = "".join(
        f'  rule {{\n    alert  = "{r["name"]}"\n    expr   = {json.dumps(r["expr"])}\n'
        f'    for    = "{r["for"]}"\n    labels = {{ severity = "{r["severity"]}" }}\n  }}\n'
        for r in rules["rules"]
    )
    return (f'locals {{\n  clusters = [\n{listed}  ]\n  metrics = {{\n{metrics}  }}\n}}\n\n'
            f'resource "mimir_rule_group_alerting" "platform" {{\n  name      = "platform"\n'
            f'  namespace = "platform"\n{blocks}}}\n{GUARDS}')
