"""Independent verification: what the agents reported versus the state a probe actually sees."""

from rollout.fleet import EVIDENCE_MAX_AGE_H, FIXED_VERSION, Fleet, Host

MIN_GROUP = {"UNREACHABLE_ACCOUNT": 3, "RESTART_PENDING": 3, "FIPS_DRIFT": 2, "STALE_EVIDENCE": 3}


def reported_ok(h: Host) -> bool:
    return h.status in ("installed", "retried_ok")


def reasons(h: Host) -> list[str]:
    out = []
    if h.status in ("timeout", "failed"):
        out.append("UNREACHABLE_ACCOUNT")
    elif h.running != FIXED_VERSION:
        out.append("RESTART_PENDING")
    if h.running == FIXED_VERSION and not h.fips:
        out.append("FIPS_DRIFT")
    if h.age_h > EVIDENCE_MAX_AGE_H:
        out.append("STALE_EVIDENCE")
    return out


def verified(h: Host) -> bool:
    return not reasons(h)


def metrics(fleet: Fleet) -> dict:
    s = fleet.in_scope
    n = len(s)
    groups = {h.group for h in s}
    rep = sum(reported_ok(h) for h in s)
    ver = sum(verified(h) for h in s)
    return {"fleet": len(fleet.hosts), "in_scope": n, "out_of_scope": len(fleet.hosts) - n,
            "reported": rep, "reported_pct": round(100 * rep / n, 1),
            "verified": ver, "verified_pct": round(100 * ver / n, 1),
            "gap": rep - ver, "templates": len(groups), "stale_templates": len(groups & fleet.stale_templates),
            "fips_ok": sum(h.fips for h in s), "fresh": sum(h.age_h <= EVIDENCE_MAX_AGE_H for h in s)}


def _group_key(cause: str, h: Host) -> str:
    return {"UNREACHABLE_ACCOUNT": h.account, "RESTART_PENDING": h.group, "FIPS_DRIFT": h.tenant or "",
            "STALE_EVIDENCE": h.region}[cause]


ATTR = {"UNREACHABLE_ACCOUNT": "account", "RESTART_PENDING": "group", "FIPS_DRIFT": "tenant",
        "STALE_EVIDENCE": "region", "STALE_TEMPLATE": "template"}


def _exposed(fleet: Fleet, cause: str, value: str) -> int:
    return sum(1 for h in fleet.in_scope if _group_key(cause, h) == value) if cause != "STALE_TEMPLATE" else \
        sum(1 for h in fleet.in_scope if h.group == value)


def findings(fleet: Fleet) -> list[dict]:
    buckets: dict[tuple[str, str], list[str]] = {}
    for h in fleet.in_scope:
        for c in reasons(h):
            buckets.setdefault((c, _group_key(c, h)), []).append(h.id)
    out = [{"id": f"{c}:{v}", "cause": c, "attr": ATTR[c], "value": v, "hosts": sorted(ids), "count": len(ids),
            "exposed": _exposed(fleet, c, v)}
           for (c, v), ids in sorted(buckets.items()) if len(ids) >= MIN_GROUP[c]]
    for g in sorted(fleet.stale_templates):
        ids = sorted(h.id for h in fleet.in_scope if h.group == g)
        out.append({"id": f"STALE_TEMPLATE:{g}", "cause": "STALE_TEMPLATE", "attr": "template", "value": g,
                    "hosts": ids, "count": len(ids), "exposed": len(ids)})
    return out


def isolated(fleet: Fleet) -> int:
    covered = {i for f in findings(fleet) for i in f["hosts"] if f["cause"] != "STALE_TEMPLATE"}
    return sum(1 for h in fleet.in_scope if not verified(h) and h.id not in covered)


def transient(fleet: Fleet) -> int:
    return sum(1 for h in fleet.in_scope if h.status == "retried_ok" and verified(h))
