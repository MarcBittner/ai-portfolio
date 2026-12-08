"""Validate a proposed routing change against the recorded incident traffic before a
human is asked to approve it. The change is replayed over the same events the agent
investigated: matched traffic is handled the way the action would handle it and the
alerting signal is recomputed. Code decides; no model is involved."""

from __future__ import annotations

from edge_agent import query
from edge_agent.events import BASE_END

KIND_FOR_DIM = {"rule_version": "rollback_rules", "pop": "drain_pop",
                "upstream": "failover_origin", "customer_id": "rate_limit_customer",
                "cert_id": "renew_cert"}
RULE_OP = {
    "rollback_rules": {"op": "pin_rules", "to": "previous rule_version"},
    "drain_pop": {"op": "drain", "shift_to": "nearest healthy POPs, weighted by load"},
    "failover_origin": {"op": "failover", "to": "standby pool in the next region"},
    "rate_limit_customer": {"op": "rate_limit", "rps": 50},
    "renew_cert": {"op": "reissue_cert", "deploy_to": "POPs serving the old cert_id"},
}
FIX_SHARE = 0.8
MAX_AFTER_RATIO = 1.5
MAX_BLAST = 0.5
MAX_HEADROOM = 0.5


def rule_for(kind: str, service: str, dim: str | None, value: str | None) -> dict:
    return {"match": {"service": service, dim: value}, **RULE_OP[kind], "ttl": "30m"}


def _signal(rows: list[dict], signal: str) -> float:
    return query.metric(rows, "error_rate" if signal == "error_rate" else "p95")


def _headroom(events: list[dict], dim: str, value: str) -> float | None:
    inc = [e for e in events if e["ts"] >= BASE_END]
    moved = sum(e[dim] == value for e in inc)
    others = len(inc) - moved
    if not others or not moved:
        return None
    return round(moved / others, 3)


def replay(events: list[dict], service: str, signal: str, slow_ms: float, dim: str,
           value: str, kind: str | None = None) -> dict:
    if dim not in KIND_FOR_DIM:
        raise query.QueryError(f"no mitigation is defined for {dim!r}")
    kind = kind or KIND_FOR_DIM[dim]
    inc = [e for e in events if e["service"] == service and e["ts"] >= BASE_END]
    base = [e for e in events if e["service"] == service and e["ts"] < BASE_END]
    matched = [e for e in inc if e[dim] == value]
    rest = [e for e in inc if e[dim] != value]
    bad = [e for e in inc if query.is_bad(e, signal, slow_ms)]
    bad_hit = [e for e in matched if query.is_bad(e, signal, slow_ms)]
    if kind == "rate_limit_customer":
        after_pool = rest
    else:
        step = max(1, len(base) // max(1, len(matched)))
        after_pool = rest + base[::step][:len(matched)]
    floor = 0.02 if signal == "error_rate" else 1.0
    before, after = _signal(inc, signal), _signal(after_pool, signal)
    baseline = _signal(base, signal)
    avoided = round(len(bad_hit) / len(bad), 3) if bad else 0.0
    share = round(len(matched) / len(inc), 3) if inc else 0.0
    checks = [
        {"name": "fixes the alert", "ok": avoided >= FIX_SHARE and after <= MAX_AFTER_RATIO
         * max(baseline, floor),
         "detail": f"covers {int(avoided * 100)}% of the bad events; {signal} would go "
                   f"from {round(before, 3)} to {round(after, 3)} (baseline "
                   f"{round(baseline, 3)})"},
        {"name": "blast radius", "ok": share <= MAX_BLAST,
         "detail": f"touches {int(share * 100)}% of {service} traffic "
                   f"({len(matched)} requests, {len({e['customer_id'] for e in matched})} "
                   f"customers); limit {int(MAX_BLAST * 100)}%"},
    ]
    if kind in ("drain_pop", "failover_origin"):
        inc_all = _headroom(events, dim, value)
        checks.append({
            "name": "capacity of the rest", "ok": inc_all is not None
            and inc_all <= MAX_HEADROOM,
            "detail": ("nothing would carry the moved traffic" if inc_all is None else
                       f"the other {dim} values would carry {int(inc_all * 100)}% more "
                       f"load; limit {int(MAX_HEADROOM * 100)}%")})
    return {"kind": kind, "service": service, "dimension": dim, "value": value,
            "rule": rule_for(kind, service, dim, value), "checks": checks,
            "safe": all(c["ok"] for c in checks), "matched": len(matched),
            "before": round(before, 4), "after": round(after, 4),
            "baseline": round(baseline, 4), "bad_covered": avoided}
