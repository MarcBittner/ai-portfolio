"""The lasting fix for each cause, and the postmortem draft."""

from .telemetry import Change, clock


def _alert(name: str, severity: int, query: str, threshold: float) -> str:
    return f'''resource "azurerm_monitor_scheduled_query_rules_alert_v2" "{name}" {{
  name                 = "{name.replace("_", "-")}"
  resource_group_name  = var.resource_group_name
  location             = var.location
  scopes               = [var.log_analytics_workspace_id]
  severity             = {severity}
  evaluation_frequency = "PT5M"
  window_duration      = "PT15M"

  criteria {{
    query                   = <<-KQL
{query}
    KQL
    time_aggregation_method = "Maximum"
    metric_measure_column   = "value"
    operator                = "GreaterThan"
    threshold               = {threshold}
  }}

  action {{
    action_groups = [var.on_call_action_group_id]
  }}
}}'''


def fix_for(cause: str, service: str) -> dict:
    if cause == "deploy":
        return {
            "summary": "Roll back, then release through a 10% canary that stops "
                       "itself when the new version fails more than the old one.",
            "change": "strategy:\n  canary:\n    steps:\n"
                      "      - setWeight: 10\n      - pause: {duration: 5m}\n"
                      "      - analysis:\n          templates:\n"
                      "            - templateName: error-rate-vs-stable\n"
                      "      - setWeight: 100",
            "terraform": _alert(
                f"{service}_new_version_errors".replace("-", "_"), 1,
                f'      AppRequests\n      | where AppRoleName == "{service}"\n'
                "      | summarize value = 100.0 * countif(Success == false) / count()\n"
                "          by AppVersion", 1),
            "actions": [
                ("Roll back the release", "on-call engineer"),
                ("Add the canary step to the shared release pipeline", "platform"),
                ("Put timeout changes under load test before release", "service team"),
            ],
        }
    if cause == "logging":
        return {
            "summary": "Put the logger back to WARNING, block DEBUG in production "
                       "and alert on ingestion before the invoice does.",
            "change": '- logging.getLogger("oauth").setLevel(logging.DEBUG)\n'
                      '+ logging.getLogger("oauth").setLevel(settings.log_level)\n'
                      "\n# config check in the release pipeline\n"
                      '+ assert settings.log_level != "DEBUG" or env != "production"',
            "terraform": _alert(
                f"{service}_log_ingestion".replace("-", "_"), 2,
                f'      ContainerLogV2\n      | where ContainerName == "{service}"\n'
                "      | summarize value = sum(_BilledSize) / 1e9", 1),
            "actions": [
                ("Set the logger back and redeploy", "service team"),
                ("Fail the release when production config asks for DEBUG", "platform"),
                ("Check the dumped payloads for tokens or personal data", "security"),
            ],
        }
    return {
        "summary": "Raise the replica ceiling to cover the surge and alert when "
                   "the autoscaler has nothing left to add.",
        "change": "apiVersion: autoscaling/v2\nkind: HorizontalPodAutoscaler\n"
                  f"metadata:\n  name: {service}\nspec:\n  minReplicas: 4\n"
                  "- maxReplicas: 8\n+ maxReplicas: 16",
        "terraform": _alert(
            f"{service}_at_replica_limit".replace("-", "_"), 2,
            f'      KubePodInventory\n      | where ControllerName startswith '
            f'"{service}"\n      | summarize value = dcount(Name)', 15),
        "actions": [
            ("Raise maxReplicas and confirm node pool headroom", "platform"),
            ("Load test to three times normal traffic each release", "service team"),
            ("Alert when replicas reach the ceiling", "platform"),
        ],
    }


def postmortem(
    title: str, service: str, result: dict, changes: list[Change], fix: dict,
    replay: dict, price_per_gb: float,
) -> str:
    cause = result["cause"]
    top = next(h for h in result["hypotheses"] if h["id"] == cause)
    others = [h for h in result["hypotheses"] if h["id"] != cause]
    start, first = result["onset"], result["alerts"][0]
    hit = result["impact"]
    lines = [
        f"# Postmortem draft: {title} ({service})",
        "",
        "## Summary",
        f"{top['name']}. Started {clock(start)}, first alert "
        f"{clock(first['minute'])} ({first['minute'] - start} min later).",
        "",
        "## Timeline",
    ]
    events = [(c.minute, f"deploy {c.service} {c.version}: {c.summary}")
              for c in changes if c.service == service]
    events.append((start, "telemetry leaves its normal range"))
    events += [(a["minute"], f"alert: {a['rule']} ({a['detail']})")
               for a in result["alerts"]]
    lines += [f"- {clock(m)} {text}" for m, text in sorted(events)]
    lines += [
        "",
        "## Impact in the window",
        f"- Failed requests above normal: {hit['failed_requests']:,}",
        f"- Minutes with p95 over twice normal: {hit['slow_minutes']}",
        f"- Extra log data: {hit['extra_log_gb']} GB "
        f"(about ${hit['extra_log_gb'] * price_per_gb:,.2f} at "
        f"${price_per_gb:.2f} per GB)",
        "",
        "## Root cause evidence",
    ]
    lines += [f"- {c['label']}: {c['seen']}" for c in top["checks"]]
    lines += ["", "## Ruled out"]
    for h in others:
        failed = next((c for c in h["checks"] if not c["passed"]), None)
        if failed:
            lines.append(f"- {h['name']}: {failed['label'].lower()} is false "
                         f"({failed['seen']})")
    lines += ["", "## Lasting fix", fix["summary"], "",
              "Replayed on the same traffic with the fix:"]
    lines += [f"- {k.replace('_', ' ')}: {hit[k]:,} -> {replay[k]:,}" for k in hit]
    lines += ["", "## Actions"]
    lines += [f"- [ ] {what} (owner: {who})" for what, who in fix["actions"]]
    lines += ["", "## Still to confirm by a person",
              "- Who was affected and whether anyone needs to be told."]
    return "\n".join(lines)
