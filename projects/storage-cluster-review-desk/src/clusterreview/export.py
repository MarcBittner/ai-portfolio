"""Hand-off to the monitoring stack: Prometheus text, VictoriaMetrics or Prometheus rules, Grafana dashboard."""

from __future__ import annotations

from typing import Any

from . import data, review


def metrics() -> str:
    lines = []
    for metric, (label, _, _, _) in data.METRICS.items():
        lines += [f"# HELP cluster_{metric} {label}", f"# TYPE cluster_{metric} gauge"]
        lines += [f'cluster_{metric}{{cluster="{c.name}"}} {data.series(c.name, metric)[-1]}' for c in data.CLUSTERS]
    return "\n".join(lines) + "\n"


def alert_rules() -> str:
    out = ["groups:", "- name: early-warning", "  rules:"]
    for metric, (label, unit, limit, _) in data.METRICS.items():
        days = review.HARDWARE_LEAD_DAYS if metric == "disk_used" else review.HORIZON_DAYS
        name = "".join(w.title() for w in metric.split("_"))
        out += [
            f"  - alert: {name}OverLimit",
            f"    expr: cluster_{metric} >= {limit:g}",
            "    for: 15m",
            "    labels: {severity: page}",
            f"  - alert: {name}Trend",
            f"    expr: predict_linear(cluster_{metric}[{review.FIT_DAYS}d], {days} * 86400) >= {limit:g} and cluster_{metric} < {limit:g}",
            "    for: 6h",
            "    labels: {severity: ticket}",
            "    annotations:",
            f'      summary: "{label} will reach {limit:g} {unit} within {days} days on {{{{ $labels.cluster }}}}"',
        ]
    return "\n".join(out) + "\n"


def dashboard() -> dict[str, Any]:
    panels = [
        {
            "id": i + 1, "type": "timeseries", "title": label,
            "gridPos": {"x": (i % 2) * 12, "y": (i // 2) * 8, "w": 12, "h": 8},
            "targets": [{"expr": f"cluster_{metric}", "legendFormat": "{{cluster}}"}],
            "fieldConfig": {"defaults": {"thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}, {"color": "red", "value": limit}]}}},
        }
        for i, (metric, (label, _, limit, _)) in enumerate(data.METRICS.items())
    ]
    return {"title": "Storage cluster early warning", "schemaVersion": 39, "time": {"from": "now-35d", "to": "now"}, "panels": panels}
