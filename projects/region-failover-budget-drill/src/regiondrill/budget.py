"""Per-tenant error budget cost of a plan, in full-outage-equivalent minutes."""

from __future__ import annotations

from . import gate
from .world import REGIONS, SLO, TENANTS

WINDOW_MIN = 30 * 24 * 60


def timeline(steps: list[str]) -> list[dict]:
    clock = gate.DETECT_MIN + gate.APPROVAL_MIN
    out = []
    for step in steps:
        clock += gate.ACTIONS[step][0]
        out.append({"action": step, "done_at_min": clock})
    return out


def impact_minutes(sig: dict, steps: list[str]) -> float:
    """Minutes of customer impact, weighted by the share of requests failing."""
    failing = sig["login_error_pct"] / 100
    done = {t["action"]: t["done_at_min"] for t in timeline(steps)}
    natural = sig["natural_recovery_min"]
    fixed_at = natural
    moved = "shift_traffic" in done and gate.region_down(sig) and gate.residency_ok(sig)
    if moved and gate.headroom(sig, "scale_target" in done) >= 0:
        fixed_at = min(natural, done["shift_traffic"])
    if "rollback_release" in done and not gate.region_down(sig):
        fixed_at = min(natural, done["rollback_release"])
    minutes = failing * fixed_at
    if "token_only_mode" in done and done["token_only_mode"] < natural:
        minutes = failing * done["token_only_mode"] + gate.TOKEN_ONLY_FAILING * (natural - done["token_only_mode"])
    # a needless region move drops live sessions while DNS and caches settle
    if "shift_traffic" in done and not gate.region_down(sig):
        minutes += 12
    return round(minutes, 1)


def data_loss_s(sig: dict, steps: list[str]) -> int:
    return sig["aurora_replica_lag_s"] if "promote_database" in steps else 0


def report(sig: dict, steps: list[str]) -> list[dict]:
    hit = impact_minutes(sig, steps)
    rows = []
    for t in TENANTS:
        if t["home"] != sig["region"]:
            continue
        budget = WINDOW_MIN * (100 - SLO[t["tier"]]) / 100
        left = budget - t["used_min"] - hit
        rows.append({"tenant": t["name"], "tier": t["tier"], "slo": SLO[t["tier"]], "budget_min": round(budget, 1),
                     "used_before_min": t["used_min"], "drill_min": hit, "left_min": round(left, 1),
                     "burn_pct": round(100 * hit / budget), "breached": left < 0})
    return rows


def compare(sig: dict, steps: list[str]) -> list[dict]:
    naive = ["page_commander", "promote_database", "shift_traffic"]
    out = []
    for name, plan in (("Gated plan", steps), ("Do nothing", []), ("Fail over without checks", naive)):
        rows = report(sig, plan)
        out.append({"name": name, "impact_min": impact_minutes(sig, plan), "breached": sum(r["breached"] for r in rows),
                    "tenants": len(rows), "data_loss_s": data_loss_s(sig, plan),
                    "residency_violation": "shift_traffic" in plan and not gate.residency_ok(sig)})
    return out


def commander(hour: int) -> dict:
    team = "APAC" if hour < 8 else "EMEA" if hour < 16 else "Americas"
    nxt = {"APAC": ("EMEA", 8), "EMEA": ("Americas", 16), "Americas": ("APAC", 24)}[team]
    return {"team": team, "hands_to": nxt[0], "handoff_utc": f"{nxt[1] % 24:02d}:00"}


def facts(sig: dict, steps: list[str]) -> dict:
    rows = report(sig, steps)
    base = compare(sig, steps)
    return {
        "region": sig["region"], "target": sig["target"], "region_load_rps": REGIONS[sig["region"]]["load_rps"],
        "impact_min": base[0]["impact_min"], "impact_min_if_nothing_done": base[1]["impact_min"],
        "recovery_min": timeline(steps)[-1]["done_at_min"] if steps else 0,
        "data_loss_s": data_loss_s(sig, steps), "tenants_in_region": len(rows),
        "tenants_over_budget": sum(r["breached"] for r in rows),
        "over_budget_names": [r["tenant"] for r in rows if r["breached"]],
        "steps_run": steps, "login_error_pct": sig["login_error_pct"],
    }
