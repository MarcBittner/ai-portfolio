from .common import normalize_with

META = {
    "title": "Payments platform SLO program",
    "blurb": "A regulated payments platform runs an SLO program across every service in its platform "
             "pillar: stablecoin mint and redeem, the payments network API, the ledger and the deploy "
             "pipeline. For each service the planner works out the SLO its stack can honestly support, "
             "the burn-rate alert that matches the window, and which remediation wave brings it to target. "
             "A model proposes the plan; code checks the math and refuses quiet loosening. Services and "
             "numbers are invented.",
    "foot": "Availability figures are illustrative round numbers, not vendor SLAs.",
}

TARGETS = ["99.0", "99.5", "99.9", "99.95", "99.99"]
PLATFORM = 99.95
DB = {"Aurora Postgres multi-AZ": 99.99, "RDS Postgres multi-AZ": 99.95, "RDS Postgres single-AZ": 99.5,
      "DocumentDB multi-AZ": 99.9, "DocumentDB single-AZ": 99.5}
ALERTS = ["none", "threshold-only", "burn-rate"]
PAGE_BUDGET_FRACTION = 0.02
MAX_PAGES_WEEK = 7

FIELDS = [
    {"key": "team", "label": "Service", "type": "text"},
    {"key": "db", "label": "Database", "type": "select", "options": list(DB)},
    {"key": "dep", "label": "Weakest external dependency (% availability)", "type": "number",
     "min": 90, "max": 100},
    {"key": "slo_target", "label": "SLO target the team wants (%)", "type": "select", "options": TARGETS},
    {"key": "window_days", "label": "SLO window (days)", "type": "select", "options": ["7", "28", "30"]},
    {"key": "alerts", "label": "Alerting today", "type": "select", "options": ALERTS},
    {"key": "page_burn", "label": "Page when burn rate exceeds", "type": "number", "min": 0, "max": 1000},
    {"key": "pages_week", "label": "Pages per on-call week", "type": "number", "min": 0, "max": 500},
    {"key": "deploys_week", "label": "Deploys per week", "type": "number", "min": 0, "max": 2000},
]

SCENARIOS = [
    {"label": "Mint and redeem API: wants 99.99 on single-AZ",
     "inp": {"team": "mint-redeem-api", "db": "RDS Postgres single-AZ", "dep": 99.9, "slo_target": "99.99",
             "window_days": "30", "alerts": "threshold-only", "page_burn": 2, "pages_week": 14,
             "deploys_week": 40}},
    {"label": "Cross-border payout service: no alerting yet",
     "inp": {"team": "cross-border-payouts", "db": "Aurora Postgres multi-AZ", "dep": 99.99,
             "slo_target": "99.9", "window_days": "28", "alerts": "none", "page_burn": 0,
             "pages_week": 3, "deploys_week": 12}},
    {"label": "Wallet webhook delivery: noisy on-call",
     "inp": {"team": "wallet-webhooks", "db": "DocumentDB multi-AZ", "dep": 99.95, "slo_target": "99.5",
             "window_days": "30", "alerts": "burn-rate", "page_burn": 14.4, "pages_week": 22,
             "deploys_week": 25}},
    {"label": "Reserve attestation reports: already at target",
     "inp": {"team": "reserve-reports", "db": "RDS Postgres multi-AZ", "dep": 99.95, "slo_target": "99.5",
             "window_days": "30", "alerts": "burn-rate", "page_burn": 14.4, "pages_week": 2,
             "deploys_week": 8}},
]

RISKY = {"slo_target": "99.99", "window_days": "30", "page_burn": 2, "alerts": "threshold-only", "wave": 1}


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def ceiling(inp: dict) -> float:
    return round(PLATFORM * DB[inp["db"]] * inp["dep"] / 10000, 3)


def correct_burn(window_days) -> float:
    return round(PAGE_BUDGET_FRACTION * float(window_days) * 24, 1)


def budget_min(target, window_days) -> float:
    return round((1 - float(target) / 100) * float(window_days) * 1440, 1)


def best_target(inp: dict) -> str:
    cap = ceiling(inp)
    ok = [t for t in TARGETS if float(t) <= cap and float(t) <= float(inp["slo_target"])]
    return ok[-1] if ok else TARGETS[0]


def analyze(inp: dict) -> dict:
    cap, f = ceiling(inp), []
    if float(inp["slo_target"]) > cap:
        f.append({"sev": "bad", "text": f"target {inp['slo_target']}% is above what the stack can deliver "
                  f"({cap}% = platform x database x dependency); no amount of alerting fixes that"})
    if inp["alerts"] != "burn-rate":
        f.append({"sev": "bad", "text": f"alerting is {inp['alerts']}: it will page on blips and miss slow burns"})
    elif abs(inp["page_burn"] - correct_burn(inp["window_days"])) > 0.1 * correct_burn(inp["window_days"]):
        f.append({"sev": "bad", "text": f"page threshold {inp['page_burn']}x does not match a "
                  f"{PAGE_BUDGET_FRACTION:.0%}-of-budget-in-one-hour burn for a {inp['window_days']}-day window "
                  f"({correct_burn(inp['window_days'])}x)"})
    if inp["pages_week"] > MAX_PAGES_WEEK:
        f.append({"sev": "bad", "text": f"{inp['pages_week']:.0f} pages per on-call week is above {MAX_PAGES_WEEK}: "
                  "fix the noise before adding new alerts"})
    if not f:
        f.append({"sev": "ok", "text": "stack, alerting and on-call load all support the target"})
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Stack ceiling", "value": f"{cap}%", "flag": "bad" if float(inp["slo_target"]) > cap else "ok"},
        {"label": "Error budget", "value": f"{budget_min(inp['slo_target'], inp['window_days'])} min"},
        {"label": "Pages / week", "value": f"{inp['pages_week']:.0f}", "flag": "bad" if inp["pages_week"] > MAX_PAGES_WEEK else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"}],
        "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, "slo_target": prop["slo_target"], "window_days": prop["window_days"],
            "page_burn": prop["page_burn"], "alerts": prop["alerts"],
            "pages_week": inp["pages_week"] if prop["wave"] != 3 else min(inp["pages_week"], MAX_PAGES_WEEK)}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    keys = ("slo_target", "window_days", "page_burn", "alerts", "wave")
    if strict and any(k not in obj for k in keys):
        return None
    try:
        prop = {"slo_target": str(obj.get("slo_target", inp["slo_target"])).rstrip("%"),
                "window_days": str(int(float(obj.get("window_days", inp["window_days"])))),
                "page_burn": float(obj.get("page_burn", inp["page_burn"])),
                "alerts": str(obj.get("alerts", inp["alerts"])),
                "wave": int(obj.get("wave", 2))}
    except (TypeError, ValueError):
        return None
    if prop["slo_target"] in ("99.90", "99.900"):
        prop["slo_target"] = "99.9"
    if prop["slo_target"] not in TARGETS or prop["window_days"] not in ("7", "28", "30"):
        return None
    if prop["alerts"] not in ALERTS or prop["wave"] not in (1, 2, 3):
        return None
    return prop


def wave_for(inp: dict) -> int:
    if inp["pages_week"] > MAX_PAGES_WEEK:
        return 3
    return 1 if inp["alerts"] == "burn-rate" and inp["deploys_week"] < 15 else 2


def validate(inp: dict, prop: dict) -> list[dict]:
    new = apply(inp, prop)
    cap = ceiling(inp)
    want = best_target(inp)
    right = correct_burn(prop["window_days"])
    checks = [
        {"rule": "target within the stack ceiling", "ok": float(prop["slo_target"]) <= cap,
         "detail": f"{prop['slo_target']}% is above the {cap}% the stack can deliver"},
        {"rule": "target not loosened without cause", "ok": float(prop["slo_target"]) >= float(want),
         "detail": f"{prop['slo_target']}% is lower than the {want}% the stack supports"},
        {"rule": "burn-rate alerting", "ok": prop["alerts"] == "burn-rate",
         "detail": "pages must come from burn rate, not raw thresholds"},
        {"rule": "page threshold matches the window", "ok": abs(prop["page_burn"] - right) <= 0.1 * right,
         "detail": f"{prop['page_burn']}x is not within 10% of {right}x"},
        {"rule": "noisy teams go last", "ok": inp["pages_week"] <= MAX_PAGES_WEEK or prop["wave"] == 3,
         "detail": f"{inp['pages_week']:.0f} pages a week: wave must be 3 until the noise is fixed"},
    ]
    after = analyze(new)
    checks.append({"rule": "resulting plan has no blocking finding", "ok": after["ok"],
                   "detail": "; ".join(x["text"] for x in after["findings"] if x["sev"] == "bad") or "clean"})
    return checks


def rule_proposal(inp: dict) -> dict:
    return {"slo_target": best_target(inp), "window_days": inp["window_days"],
            "page_burn": correct_burn(inp["window_days"]), "alerts": "burn-rate", "wave": wave_for(inp)}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are an SRE rolling a reliability standard out to a team. Reply with ONE JSON object "
              "only, keys: slo_target (string from the list), window_days, page_burn (number), alerts, "
              "wave (1, 2 or 3). No prose.")
    user = (f"Allowed targets: {', '.join(TARGETS)}. Alerts: {', '.join(ALERTS)}. Team {inp['team']}: "
            f"stack ceiling {ceiling(inp)}%, wants {inp['slo_target']}% over {inp['window_days']} days, "
            f"alerting {inp['alerts']}, {inp['pages_week']:.0f} pages/week, {inp['deploys_week']:.0f} deploys/week. "
            f"Page when {PAGE_BUDGET_FRACTION:.0%} of the budget burns in one hour: page_burn is "
            f"{correct_burn(7)} for a 7 day window, {correct_burn(28)} for 28, {correct_burn(30)} for 30. "
            f"Use alerts burn-rate. Pick the highest target that is not above the ceiling or what the team wants. Wave 1 = ready now, "
            f"2 = normal, 3 = fix on-call noise first. Problems: "
            f"{'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    w, b = prop["window_days"], prop["page_burn"]
    return (f"slo: {inp['team']}-availability\n  target: {prop['slo_target']}%\n  window: {w}d\n"
            f"  error_budget_minutes: {budget_min(prop['slo_target'], w)}\n"
            f"alert: {inp['team']}-fast-burn\n  page_if: burn_rate_1h > {b}  and  burn_rate_5m > {b}\n"
            f"  ticket_if: burn_rate_6h > 1\nrollout_wave: {prop['wave']}\n")


def _c(**kw):
    base = {"team": "t", "db": "Aurora Postgres multi-AZ", "dep": 99.95, "slo_target": "99.5",
            "window_days": "30", "alerts": "burn-rate", "page_burn": 14.4, "pages_week": 2,
            "deploys_week": 10}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("healthy team", _c(), True),
    ("target above ceiling", _c(db="RDS Postgres single-AZ", slo_target="99.9"), False),
    ("single-AZ with a modest target", _c(db="RDS Postgres single-AZ", slo_target="99.0"), True),
    ("threshold-only alerts", _c(alerts="threshold-only"), False),
    ("no alerts", _c(alerts="none"), False),
    ("wrong burn rate for 30 days", _c(page_burn=6), False),
    ("14.4x on a 30 day window", _c(page_burn=14.4), True),
    ("6.7x on a 7 day window", _c(window_days="7", page_burn=3.4), True),
    ("noisy on-call", _c(pages_week=20), False),
    ("weak external dependency", _c(dep=99.0), False),
]
_N = _c(pages_week=20, slo_target="99.5", db="DocumentDB multi-AZ")
EVAL_GUARD = [
    ("rule plan for a noisy team", _N,
     {"slo_target": "99.5", "window_days": "30", "page_burn": 14.4, "alerts": "burn-rate", "wave": 3}, True),
    ("noisy team put in wave 1", _N,
     {"slo_target": "99.5", "window_days": "30", "page_burn": 14.4, "alerts": "burn-rate", "wave": 1}, False),
    ("target above the ceiling", _c(db="RDS Postgres single-AZ", slo_target="99.99"),
     {"slo_target": "99.99", "window_days": "30", "page_burn": 14.4, "alerts": "burn-rate", "wave": 2}, False),
    ("loosened for no reason", _c(slo_target="99.5"),
     {"slo_target": "99.0", "window_days": "30", "page_burn": 14.4, "alerts": "burn-rate", "wave": 2}, False),
    ("threshold alerts kept", _c(alerts="none"),
     {"slo_target": "99.5", "window_days": "30", "page_burn": 14.4, "alerts": "threshold-only", "wave": 2}, False),
    ("burn rate copied from a 7 day window", _c(),
     {"slo_target": "99.5", "window_days": "30", "page_burn": 3.4, "alerts": "burn-rate", "wave": 2}, False),
]
