"""Turns a checked configuration into settings-as-code YAML, DQL and a change record."""

import yaml

from .scenarios import MASKS

SEVERITY_LEVEL = {"AVAILABILITY": "AVAILABILITY", "ERROR": "ERRORS", "SLOWDOWN": "PERFORMANCE",
                  "RESOURCE": "RESOURCE_CONTENTION"}


def settings_yaml(svc, cfg):
    name = svc["id"]
    zone_rules = [{"attribute": "KUBERNETES_NAMESPACE", "equals": cfg["zone"]["namespace"]}]
    if cfg["zone"]["environment"]:
        zone_rules.append({"attribute": "HOST_GROUP_ENVIRONMENT", "equals": cfg["zone"]["environment"]})
    objects = [
        {"id": f"{name}-zone", "schema": "builtin:management-zones",
         "value": {"name": cfg["zone"]["name"], "rules": zone_rules}},
        {"id": f"{name}-tags", "schema": "builtin:tags.auto-tagging",
         "value": [{"key": k, "value": v} for k, v in cfg["tags"].items() if v]},
        {"id": f"{name}-alerting", "schema": "builtin:alerting.profile",
         "value": {"managementZone": cfg["zone"]["name"], "notify": cfg["alerting"]["channel"],
                   "severityRules": [{"severityLevel": SEVERITY_LEVEL[s], "delayInMinutes": m}
                                     for s, m in cfg["alerting"]["delay_minutes"].items()]}},
        {"id": f"{name}-slo", "schema": "builtin:monitoring.slo",
         "value": {"name": f"{name} availability", "target": cfg["slo"]["target"], "timeframe": cfg["slo"]["window"],
                   "metricExpression": "100 * builtin:service.errors.total.successCount:splitBy() "
                                       "/ builtin:service.requestCount.total:splitBy()"}},
        {"id": f"{name}-masking", "schema": "builtin:logmonitoring.sensitive-data-masking-settings",
         "value": [{"rule": c, "expression": MASKS[c][0], "replacement": MASKS[c][1]} for c in cfg["masking"]]},
        {"id": f"{name}-access", "schema": "access-policy",
         "value": [{"group": a["group"], "allow": [f"settings:objects:{a['permission']}"]} for a in cfg["access"]]},
    ]
    return yaml.safe_dump({"configs": objects}, sort_keys=False, width=100)


def queries(svc):
    namespace = svc["namespace"]
    return [
        {"title": "Errors by deployment, to troubleshoot a failure-rate problem",
         "dql": f'fetch logs\n| filter k8s.namespace.name == "{namespace}" and loglevel == "ERROR"\n'
                "| summarize errors = count(), by:{bin(timestamp, 5m), k8s.deployment.name}"},
        {"title": "Unmasked e-mail addresses still arriving, to verify masking after rollout",
         "dql": f'fetch logs\n| filter k8s.namespace.name == "{namespace}" and contains(content, "@")\n'
                "| summarize leaks = count(), by:{k8s.deployment.name}"},
    ]


def change_record(svc, cfg, checks, problems, logs):
    lines = [f"# Change record: onboard {svc['id']} to monitoring",
             "", f"Team {svc['team']}, tier {svc['tier']}, namespace {svc['namespace']}, cluster {svc['cluster']}.",
             "", "## Standards checks", ""]
    lines += [f"- PASS {c['title']}" for c in checks]
    lines += ["", "## Problem replay", ""]
    lines += [f"- {p['title']} ({p['environment']}): {p['outcome']}" for p in problems]
    lines += ["", "## Masking tests", ""]
    lines += [f"- {t['data_class']}: {t['stored']}" for t in logs] or ["- no sensitive data declared"]
    lines += ["", "## Rollout", "",
              "1. Apply to the non-production environment and replay the problems above.",
              "2. Confirm the tag, zone and SLO appear on the service.",
              "3. Apply to production in the change window.",
              "4. Run the masking query below; it should return no rows.",
              "", "## Rollback", "", "Re-apply the previous commit of the settings file.",
              "", "## Settings", "", "```yaml", settings_yaml(svc, cfg).rstrip(), "```", "", "## Queries", ""]
    for query in queries(svc):
        lines += [query["title"], "", "```", query["dql"], "```", ""]
    return "\n".join(lines)
