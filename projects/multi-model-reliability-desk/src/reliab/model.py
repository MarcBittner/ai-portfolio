"""The service document: objective, hourly traffic, the provider chain and the organizations."""

from __future__ import annotations

import yaml

MAX_BYTES = 100_000
PAGE_1H, PAGE_6H, TICKET_24H = 14.4, 6.0, 1.0
NOISY_SHARE = 0.4
BUDGET_LOW_PCT = 75


class ReliabilityError(ValueError):
    pass


def _need(cond: bool, msg: str) -> None:
    if not cond:
        raise ReliabilityError(msg)


def num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse(text: str) -> dict:
    if len(text) > MAX_BYTES:
        raise ReliabilityError("document too large")
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ReliabilityError(f"not valid YAML: {str(exc).splitlines()[0]}") from exc
    _need(isinstance(d, dict), "document must be a mapping")
    slo = d.get("slo")
    _need(isinstance(slo, dict) and num(slo.get("target")) and 50 < slo["target"] < 100 and isinstance(slo.get("window_days"), int) and slo["window_days"] > 0, "slo needs target (a percent below 100) and window_days")
    t = d.get("traffic")
    _need(isinstance(t, dict) and isinstance(t.get("requests_per_hour"), int) and t["requests_per_hour"] > 0, "traffic.requests_per_hour must be a positive whole number")
    errs = t.get("errors")
    _need(isinstance(errs, list) and 6 <= len(errs) <= 720 and all(isinstance(e, int) and 0 <= e <= t["requests_per_hour"] for e in errs), "traffic.errors must be 6 to 720 hourly counts, none above requests_per_hour")
    t.setdefault("budget_used_before_pct", 0)
    _need(num(t["budget_used_before_pct"]) and 0 <= t["budget_used_before_pct"] <= 100, "traffic.budget_used_before_pct must be 0 to 100")
    ps = d.get("providers")
    _need(isinstance(ps, list) and ps, "providers must be a non-empty list, in the order they are tried")
    for p in ps:
        _need(isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"], "every provider needs a name")
        _need(num(p.get("availability")) and 0 < p["availability"] <= 100 and num(p.get("p95_ms")) and p["p95_ms"] > 0 and num(p.get("timeout_ms")) and p["timeout_ms"] > 0, f"provider {p.get('name')}: availability, p95_ms and timeout_ms are required")
        p.setdefault("family", p["name"])
    _need(num(d.get("deadline_ms")) and d["deadline_ms"] > 0, "deadline_ms is required")
    orgs = d.get("orgs") or []
    _need(isinstance(orgs, list) and all(isinstance(o, dict) and isinstance(o.get("name"), str) and num(o.get("peak_rpm")) for o in orgs), "orgs must be a list of {name, peak_rpm, limit_rpm}")
    _need(num(d.get("capacity_rpm")) and d["capacity_rpm"] > 0 or not orgs, "capacity_rpm is required when orgs are listed")
    d["orgs"] = orgs
    d.setdefault("service", "service")
    d.setdefault("title", "reliability review")
    return d


def dump(obj: object) -> str:
    return yaml.safe_dump(obj, sort_keys=False, default_flow_style=False)
