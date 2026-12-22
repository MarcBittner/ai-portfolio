"""Datadog SLO and burn rate monitor as Terraform, generated from the same target the board uses."""

from .budget import FAST_BURN, SLOW_BURN


def render(service: dict) -> str:
    name = service["id"].replace("-", "_")
    blocks = [
        f'''resource "datadog_service_level_objective" "{name}" {{
  name = "{service["name"]}"
  type = "metric"
  query {{
    numerator   = "sum:sli.good{{service:{service["id"]}}}.as_count()"
    denominator = "sum:sli.total{{service:{service["id"]}}}.as_count()"
  }}
  thresholds {{
    timeframe = "30d"
    target    = {service["target"]}
  }}
  tags = ["service:{service["id"]}", "managed-by:terraform"]
}}'''
    ]
    for label, long_w, short_w, rate, notify in (("fast", "1h", "5m", FAST_BURN, "@pagerduty"), ("slow", "6h", "30m", SLOW_BURN, "@slack-reliability")):
        blocks.append(
            f'''resource "datadog_monitor" "{name}_{label}_burn" {{
  name    = "{service["name"]}: {label} error budget burn"
  type    = "slo alert"
  query   = "burn_rate(\\"${{datadog_service_level_objective.{name}.id}}\\").over(\\"30d\\").long_window(\\"{long_w}\\").short_window(\\"{short_w}\\") > {rate:g}"
  message = "{service["name"]} is spending its error budget {rate:g} times too fast. {notify}"
  monitor_thresholds {{
    critical = {rate:g}
  }}
}}'''
        )
    return "\n\n".join(blocks) + "\n"
