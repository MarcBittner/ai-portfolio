"""What leaves the service: Dynatrace-shaped SLOs and a ServiceNow event. Not sent."""

from . import spec, telemetry


def dynatrace_slos(environments=("non-production", "production")) -> list[dict]:
    """One classic `builtin:monitoring.slo` settings object per objective and stage."""
    journey = spec.load()
    fast = journey["burn_alerts"][0]["factor"]
    out = []
    for env in environments:
        for o in journey["objectives"]:
            metric = ("builtin:synthetic.browser.availability.location.total"
                      if o["sli"] == "availability"
                      else "builtin:service.response.time")
            expression = (
                f"({metric}:splitBy())" if o["sli"] == "availability" else
                f"({metric}:partition(\"latency\",value(\"good\",lt("
                f"{o['threshold_ms'] * 1000}))):splitBy():count)"
            )
            out.append({
                "schemaId": "builtin:monitoring.slo",
                "scope": "environment",
                "value": {
                    "enabled": True,
                    "name": f"{journey['journey']} {o['id']} [{env}]",
                    "metricName": f"{journey['journey']}_{o['id']}".replace("-", "_"),
                    "metricExpression": expression,
                    "evaluationType": "AGGREGATE",
                    "filter": f"type(\"SERVICE\"),tag(\"journey:{journey['journey']}\"),"
                              f"tag(\"env:{env}\")",
                    "evaluationWindow": f"-{journey['window_days']}d",
                    "targetSuccess": o["target"],
                    "targetWarning": round(o["target"] + (100 - o["target"]) / 2, 3),
                    "errorBudgetBurnRate": {
                        "burnRateVisualizationEnabled": True,
                        "fastBurnThreshold": fast,
                    },
                },
            })
    return out


def servicenow_event(alert: dict, step_id: str | None) -> dict:
    journey = spec.load()
    step = next((s for s in journey["steps"] if s["id"] == step_id), journey["steps"][0])
    return {
        "source": "Dynatrace",
        "node": step["depends_on"],
        "type": "error-budget-burn",
        "resource": journey["journey"],
        "metric_name": alert["objective"],
        "severity": "2" if alert["action"] == "page" else "4",
        "message_key": f"{journey['journey']}:{alert['objective']}:{alert['rule']}",
        "description": (
            f"{journey['title']}: error budget burning {alert['long_burn']}x "
            f"(page at {alert['factor']}x). Most errors at {step['name']}, "
            f"which depends on {step['depends_on']}."
        ),
        "additional_info": {
            "runbook": f"{journey['runbook']}#{step['id']}",
            "window_days": journey["window_days"],
            "sample_minutes": telemetry.BUCKET_MIN,
        },
    }
