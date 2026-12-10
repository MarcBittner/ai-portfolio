"""Latency SLO: 99% of requests answer within 250 ms. Page only when the 1-hour and 5-minute burn rates agree."""

from __future__ import annotations

THRESHOLD_MS = 250.0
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
    ratio = '(1 - sum(rate(http_request_duration_seconds_bucket{{le="0.25"}}[{w}])) / sum(rate(http_request_duration_seconds_count[{w}])))'
    return f"""groups:
  - name: timeseries-api-latency
    rules:
      - alert: TimeseriesLatencyFastBurn
        expr: |
          {ratio.format(w="1h")} > {PAGE_BURN} * {1 - TARGET:.2f}
          and
          {ratio.format(w="5m")} > {PAGE_BURN} * {1 - TARGET:.2f}
        labels:
          severity: page
        annotations:
          summary: "More than 1 request in 7 is over 250 ms"
"""
