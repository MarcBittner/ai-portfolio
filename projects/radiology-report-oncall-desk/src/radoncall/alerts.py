"""Replay one synthetic day against two alert strategies and count what each would have woken someone for."""

DAY = 24 * 60
# (start minute, length, share of reports missing the SLO)
REAL = [(136, 31, 0.80), (428, 44, 0.16), (870, 19, 0.34)]
CPU_SPIKES = [55, 190, 305, 512, 640, 655, 733, 1010, 1180, 1195, 1302, 1390]
RESTARTS = [222, 590, 915, 1244]
BATCH = [(60, 25), (1320, 25)]
BLIP = (1180, 6, 0.04)

RULES_YAML = """groups:
- name: report-slo
  rules:
  - alert: ReportSLOFastBurn
    expr: report:slo_miss_ratio:5m > 14 * 0.01 and report:slo_miss_ratio:1h > 14 * 0.01
    labels: {severity: page}
  - alert: ReportSLOSlowBurn
    expr: report:slo_miss_ratio:30m > 6 * 0.01 and report:slo_miss_ratio:6h > 6 * 0.01
    labels: {severity: page}
  - alert: GpuNodeNotReady
    expr: kube_node_status_condition{condition="Ready",status="true",pool="gpu"} == 0
    for: 10m
    labels: {severity: ticket}
"""


def miss_series() -> list[float]:
    s = [0.002] * DAY
    for start, length, ratio in [*REAL, BLIP]:
        for m in range(start, start + length):
            s[m] = ratio
    return s


def _window(s, m, n):
    return sum(s[max(0, m - n + 1): m + 1]) / n


def _pages(firing: list[int], quiet: int = 30) -> list[int]:
    pages, last = [], -10_000
    for m in sorted(firing):
        if m - last > quiet:
            pages.append(m)
        last = m
    return pages


def cause_pages() -> list[int]:
    firing = list(CPU_SPIKES) + list(RESTARTS) + [b + 5 for b, _ in BATCH]
    # GPU pods pending and queue depth only notice the capacity and release incidents.
    for start, length, _ in (REAL[0], REAL[2]):
        firing += range(start + 4, start + length)
    return _pages(firing, quiet=10)


def burn_pages() -> list[int]:
    s = miss_series()
    return _pages([m for m in range(DAY) if _window(s, m, 5) > 0.14 and _window(s, m, 60) > 0.14 * 0.5
                   or _window(s, m, 30) > 0.06 and _window(s, m, 360) > 0.006])


def score(pages: list[int]) -> dict:
    caught, delays, used = 0, [], set()
    for start, length, _ in REAL:
        hits = [p for p in pages if start <= p < start + length + 15]
        if hits:
            caught += 1
            delays.append(hits[0] - start)
            used.update(hits)
    return {"pages": len(pages), "incidents_caught": caught, "incidents": len(REAL),
            "false_pages": len(pages) - len(used),
            "mean_minutes_to_page": round(sum(delays) / len(delays), 1) if delays else None}


def compare() -> dict:
    return {"cause_thresholds": score(cause_pages()), "slo_burn_rate": score(burn_pages()), "rules_yaml": RULES_YAML}
