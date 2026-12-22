"""Prometheus metrics, alert rules and the Grafana dashboard, all generated from the promises in domain.py."""

import json
import time

from .domain import HOSPITALS, SCENARIOS, SLOS
from .engine import FAST_BURN, MIN_BAD, URGENT_WAIT_LIMIT_MIN, hospital_status

STARTED = time.time()


def metrics(scenario: str, elapsed_s: float | None = None) -> str:
    elapsed = time.time() - STARTED if elapsed_s is None else elapsed_s
    out = ["# TYPE study_checks_total counter"]
    for slo in SLOS:
        for hid, (_, per_hour, _share) in HOSPITALS.items():
            total = per_hour / 3600 * elapsed
            bad = total * SCENARIOS[scenario]["hits"].get(slo, {}).get(hid, 0.0)
            for result, value in (("good", total - bad), ("bad", bad)):
                out.append(f'study_checks_total{{slo="{slo}",hospital="{hid}",result="{result}"}} {value:.3f}')
    out.append("# TYPE urgent_study_oldest_wait_seconds gauge")
    for hid in HOSPITALS:
        wait = hospital_status(scenario, hid)["oldest_urgent_min"] * 60
        out.append(f'urgent_study_oldest_wait_seconds{{hospital="{hid}"}} {wait}')
    return "\n".join(out) + "\n"


def bad_ratio(slo: str, window: str) -> str:
    return (
        f'sum(increase(study_checks_total{{slo="{slo}",result="bad"}}[{window}])) '
        f'/ sum(increase(study_checks_total{{slo="{slo}"}}[{window}]))'
    )


def rules() -> str:
    lines = ["groups:", "  - name: read-promises", "    rules:"]
    for slo, s in SLOS.items():
        limit = round(FAST_BURN * (1 - s["target"]), 6)
        expr = (
            f"({bad_ratio(slo, '1h')}) > {limit} and ({bad_ratio(slo, '5m')}) > {limit} "
            f'and sum(increase(study_checks_total{{slo="{slo}",result="bad"}}[1h])) >= {MIN_BAD}'
        )
        lines += [
            f"      - alert: FastBurn_{slo}",
            f"        expr: {json.dumps(expr)}",
            "        labels: {severity: page}",
            f"        annotations: {{summary: {json.dumps('Promise at risk: ' + s['promise'])}}}",
        ]
    lines += [
        "      - alert: UrgentStudyWaiting",
        f"        expr: {json.dumps(f'urgent_study_oldest_wait_seconds > {URGENT_WAIT_LIMIT_MIN * 60}')}",
        "        for: 1m",
        "        labels: {severity: page}",
        '        annotations: {summary: "An urgent study at {{ $labels.hospital }} is waiting. Phone the hospital."}',
    ]
    return "\n".join(lines) + "\n"


def dashboard() -> dict:
    def panel(i, title, expr, x, y, w, kind="stat", unit="percentunit", legend=""):
        return {
            "id": i,
            "title": title,
            "type": kind,
            "datasource": {"type": "prometheus", "uid": "prometheus"},
            "gridPos": {"x": x, "y": y, "w": w, "h": 7},
            "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
            "targets": [{"refId": "A", "expr": expr, "legendFormat": legend}],
        }

    panels = [
        panel(1, "Who is affected: late or failed checks by hospital, last 15 min",
              'sum by (hospital) (increase(study_checks_total{result="bad"}[15m]))', 0, 0, 12, "bargauge", "none", "{{hospital}}"),
        panel(2, "Who is waiting: oldest urgent study", "urgent_study_oldest_wait_seconds", 12, 0, 12, "bargauge", "s", "{{hospital}}"),
    ]
    for n, (slo, s) in enumerate(SLOS.items()):
        panels.append(panel(3 + n, f"{s['name']}: share kept, last hour", f"1 - ({bad_ratio(slo, '1h')})", 8 * n, 7, 8))
    panels.append(
        panel(6, "What is broken: bad checks per minute by promise",
              'sum by (slo) (rate(study_checks_total{result="bad"}[5m])) * 60', 0, 14, 24, "timeseries", "none", "{{slo}}")
    )
    return {
        "uid": "study-read-promises",
        "title": "Can every hospital's study be read?",
        "schemaVersion": 39,
        "time": {"from": "now-1h", "to": "now"},
        "refresh": "30s",
        "panels": panels,
    }
