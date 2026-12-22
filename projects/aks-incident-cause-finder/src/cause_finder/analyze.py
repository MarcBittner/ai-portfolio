"""Detect the incident and test each possible cause against the telemetry."""

from statistics import mean, pstdev

from .telemetry import LOG_BYTES, MINUTES, Change, Point, Window, clock

SLO_TARGET = 0.999
BURN_LIMIT = 14.4
BASELINE = 120
GB = 1_000_000_000


def error_rate(points: list[Point]) -> float:
    total = sum(p.requests for p in points)
    return sum(p.errors for p in points) / total if total else 0.0


def gigabytes(points: list[Point]) -> float:
    return sum(sum(p.log_lines.values()) for p in points) * LOG_BYTES / GB


def _log_gb_minute(p: Point) -> float:
    return sum(p.log_lines.values()) * LOG_BYTES / GB


def _first_breach(values: list[float], run: int = 3) -> int | None:
    base = values[:BASELINE]
    limit = max(mean(base) + 6 * pstdev(base), mean(base) * 1.6)
    for m in range(BASELINE, len(values) - run + 1):
        if all(v > limit for v in values[m:m + run]):
            return m
    return None


def alerts(points: list[Point]) -> list[dict]:
    """The three alert rules, each with the first minute it would fire."""
    found = []
    budget = 1 - SLO_TARGET
    for m in range(BASELINE, len(points)):
        short = error_rate(points[m - 4:m + 1]) / budget
        long = error_rate(points[m - 59:m + 1]) / budget
        if short > BURN_LIMIT and long > BURN_LIMIT:
            found.append({"rule": "Error budget burning fast", "minute": m,
                          "detail": f"5 min burn {short:.0f}x, 60 min burn {long:.0f}x"})
            break
    base_p95 = mean(p.p95_ms for p in points[:BASELINE])
    for m in range(BASELINE, len(points)):
        if all(p.p95_ms > base_p95 * 2 for p in points[m - 4:m + 1]):
            found.append({"rule": "p95 latency over twice normal", "minute": m,
                          "detail": f"{points[m].p95_ms:.0f} ms vs {base_p95:.0f} ms"})
            break
    base_gb = mean(_log_gb_minute(p) for p in points[:BASELINE])
    for m in range(BASELINE, len(points)):
        recent = mean(_log_gb_minute(p) for p in points[m - 14:m + 1])
        if recent > base_gb * 2:
            found.append({"rule": "Log ingestion over twice normal", "minute": m,
                          "detail": f"{recent / base_gb:.1f}x normal for 15 min"})
            break
    return sorted(found, key=lambda a: a["minute"])


def onset(points: list[Point]) -> int | None:
    signals = (
        [p.errors / max(p.requests, 1) for p in points],
        [p.p95_ms for p in points],
        [_log_gb_minute(p) for p in points],
        [float(p.requests) for p in points],
    )
    hits = [m for s in signals if (m := _first_breach(s)) is not None]
    return min(hits) if hits else None


def impact(points: list[Point]) -> dict:
    base_p95 = mean(p.p95_ms for p in points[:BASELINE])
    base_gb = mean(_log_gb_minute(p) for p in points[:BASELINE])
    after = points[BASELINE:]
    normal = error_rate(points[:BASELINE])
    excess = sum(p.errors - normal * p.requests for p in after)
    return {
        "failed_requests": max(0, round(excess)),
        "slow_minutes": sum(p.p95_ms > base_p95 * 2 for p in after),
        "extra_log_gb": round(
            max(0.0, gigabytes(after) - base_gb * (MINUTES - BASELINE)), 2),
    }


def _check(label: str, passed: bool, seen: str, query: str) -> dict:
    return {"label": label, "passed": passed, "seen": seen, "query": query}


def _recent_deploy(window: Window, service: str, start: int) -> Change | None:
    near = [c for c in window.changes
            if c.service == service and 0 <= start - c.minute <= 15]
    return near[-1] if near else None


def _new_templates(points: list[Point], start: int) -> set[str]:
    before = {t for p in points[:start] for t in p.log_lines}
    return {t for p in points[start:] for t in p.log_lines} - before


def hypotheses(window: Window, service: str, start: int) -> list[dict]:
    points = window.series[service]
    base, during = points[:start], points[start:start + 45]
    deploy = _recent_deploy(window, service, start)
    rate_ratio = mean(p.requests for p in during) / mean(p.requests for p in base)
    cpu_throttled = mean(p.throttled_pct for p in during)
    at_max = sum(p.replicas >= p.max_replicas for p in during)
    base_err, now_err = error_rate(base), error_rate(during)
    dep_ratio = mean(p.dependency_ms for p in during) / mean(
        p.dependency_ms for p in base)
    base_gb = mean(_log_gb_minute(p) for p in base)
    gb_ratio = mean(_log_gb_minute(p) for p in during) / base_gb

    new_req = sum(p.new_version_requests for p in during)
    new_err = sum(p.new_version_errors for p in during)
    old_req = sum(p.requests for p in during) - new_req
    old_err = sum(p.errors for p in during) - new_err
    new_rate = new_err / new_req if new_req else 0.0
    old_rate = old_err / old_req if old_req else 0.0

    added: dict[str, float] = {}
    for tmpl in {t for p in during for t in p.log_lines}:
        now = mean(p.log_lines.get(tmpl, 0) for p in during)
        then = mean(p.log_lines.get(tmpl, 0) for p in base)
        added[tmpl] = max(0.0, now - then)
    top = max(added, key=added.get)
    top_share = added[top] / sum(added.values()) if sum(added.values()) else 0.0

    where = f'| where ServiceName == "{service}"'
    changed = (f"{deploy.version} at {clock(deploy.minute)}" if deploy
               else f"no deploy of {service} in the 15 minutes before")
    deploy_check = _check(
        "This service was deployed just before it started", deploy is not None,
        changed,
        "KubeEvents\n| where Reason == 'ScalingReplicaSet'\n"
        f"| where Name startswith '{service}'")

    return [
        {
            "id": "deploy",
            "name": "Bad deploy",
            "checks": [
                deploy_check,
                _check(
                    "Errors rose well above normal",
                    now_err > max(base_err * 5, 1 - SLO_TARGET),
                    f"{now_err:.2%} now, {base_err:.2%} before",
                    f"AppRequests\n{where.replace('ServiceName', 'AppRoleName')}\n"
                    "| summarize failed = countif(Success == false), total = count()\n"
                    "    by bin(TimeGenerated, 1m)"),
                _check(
                    "New version fails far more often than the old one",
                    new_req > 0 and new_rate > max(old_rate * 10, 0.01),
                    f"new {new_rate:.1%}, old {old_rate:.2%}" if new_req
                    else "no split by version",
                    f"AppRequests\n{where.replace('ServiceName', 'AppRoleName')}\n"
                    "| summarize failureRate = avg(toint(Success == false))\n"
                    "    by AppVersion"),
            ],
        },
        {
            "id": "logging",
            "name": "Logging change driving cost",
            "checks": [
                _check(
                    "Log volume more than doubled", gb_ratio > 2,
                    f"{gb_ratio:.1f}x normal",
                    f"ContainerLogV2\n{where.replace('ServiceName', 'ContainerName')}\n"
                    "| summarize GB = sum(_BilledSize) / 1e9 by bin(TimeGenerated, 15m)"),
                _check(
                    "One message makes up most of the extra lines",
                    gb_ratio > 2 and top_share > 0.7,
                    f'"{top}" is {top_share:.0%} of the increase' if gb_ratio > 1.2
                    else "no real increase to explain",
                    f"ContainerLogV2\n{where.replace('ServiceName', 'ContainerName')}\n"
                    "| summarize GB = sum(_BilledSize) / 1e9\n"
                    "    by tostring(LogMessage.template)\n| top 5 by GB"),
                _check(
                    "Traffic alone does not explain the volume",
                    gb_ratio > 2 and gb_ratio > rate_ratio * 1.5,
                    f"logs {gb_ratio:.1f}x, requests {rate_ratio:.1f}x",
                    f"AppRequests\n{where.replace('ServiceName', 'AppRoleName')}\n"
                    "| summarize count() by bin(TimeGenerated, 15m)"),
            ],
        },
        {
            "id": "load",
            "name": "Service struggling under load",
            "checks": [
                _check(
                    "Request rate jumped", rate_ratio > 1.5,
                    f"{rate_ratio:.1f}x normal",
                    f"AppRequests\n{where.replace('ServiceName', 'AppRoleName')}\n"
                    "| summarize count() by bin(TimeGenerated, 1m)"),
                _check(
                    "Pods are CPU throttled", cpu_throttled > 20,
                    f"{cpu_throttled:.0f}% of periods throttled",
                    "InsightsMetrics\n| where Name == "
                    "'container_cpu_cfs_throttled_periods_total'\n"
                    f"| where Tags has '{service}'"),
                _check(
                    "Autoscaler is at its replica limit", at_max >= 20,
                    f"{at_max} of {len(during)} minutes at max replicas",
                    "KubePodInventory\n"
                    f"| where ControllerName startswith '{service}'\n"
                    "| summarize dcount(Name) by bin(TimeGenerated, 1m)"),
            ],
        },
        {
            "id": "dependency",
            "name": "Exchange or other dependency got slow",
            "checks": [
                _check(
                    "Dependency response time rose", dep_ratio > 1.3,
                    f"{dep_ratio:.2f}x normal",
                    "AppDependencies\n"
                    f"{where.replace('ServiceName', 'AppRoleName')}\n"
                    "| summarize percentile(DurationMs, 95) by Target, "
                    "bin(TimeGenerated, 1m)"),
            ],
        },
    ]


def analyze(window: Window, service: str) -> dict:
    points = window.series[service]
    start = onset(points)
    fired = alerts(points)
    result = {"onset": start, "alerts": fired, "impact": impact(points),
              "cause": None, "hypotheses": [], "new_log_messages": []}
    if start is None:
        return result
    tested = hypotheses(window, service, start)
    for h in tested:
        h["passed"] = sum(c["passed"] for c in h["checks"])
        h["supported"] = h["passed"] == len(h["checks"])
    tested.sort(key=lambda h: (h["supported"], h["passed"] / len(h["checks"])),
                reverse=True)
    supported = [h["id"] for h in tested if h["supported"]]
    # two fully supported causes is not an answer
    result["cause"] = supported[0] if len(supported) == 1 else None
    result["hypotheses"] = tested
    result["new_log_messages"] = sorted(_new_templates(points, start))
    return result
