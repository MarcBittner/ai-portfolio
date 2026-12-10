"""Latency SLO: 99% of ad decisions answer within 100 ms. Page only when the 1-hour and 5-minute burn rates agree."""

from __future__ import annotations

THRESHOLD_MS = 100.0
TARGET = 0.99
PAGE_BURN = 14.4


def evaluate(traces: list[dict], bad_minutes: int) -> dict:
    latencies = sorted(t["ms"] for t in traces)
    slow_share = sum(ms > THRESHOLD_MS for ms in latencies) / len(latencies)

    def burn(window: int) -> float:
        return round(slow_share * min(bad_minutes, window) / window / (1 - TARGET), 1)

    one_hour, five_min = burn(60), burn(5)
    page = one_hour > PAGE_BURN and five_min > PAGE_BURN
    return {"threshold_ms": THRESHOLD_MS, "target": TARGET, "p50_ms": latencies[len(latencies) // 2],
            "p99_ms": latencies[min(len(latencies) - 1, int(len(latencies) * 0.99))],
            "slow_share": round(slow_share, 3), "burn_1h": one_hour, "burn_5m": five_min, "page": page,
            "why": (f"Page: both burn rates are over {PAGE_BURN}." if page
                    else f"No page: the 1-hour burn rate is {one_hour}, under {PAGE_BURN}.")}


def rules_yaml() -> str:
    ratio = ('(1 - sum(rate(ad_decision_duration_seconds_bucket{{le="0.1"}}[{w}]))'
             ' / sum(rate(ad_decision_duration_seconds_count[{w}])))')
    return f"""groups:
  - name: ad-decision-latency
    rules:
      - alert: AdDecisionLatencyFastBurn
        expr: |
          {ratio.format(w="1h")} > {PAGE_BURN} * {1 - TARGET:.2f}
          and
          {ratio.format(w="5m")} > {PAGE_BURN} * {1 - TARGET:.2f}
        labels:
          severity: page
        annotations:
          summary: "More than 1 ad decision in 7 is over 100 ms"
      - alert: AdDecisionCpuThrottled
        expr: |
          sum by (pod) (rate(container_cpu_cfs_throttled_periods_total{{container="ad-decision"}}[5m]))
          / sum by (pod) (rate(container_cpu_cfs_periods_total{{container="ad-decision"}}[5m])) > 0.25
        for: 15m
        labels:
          severity: ticket
"""
