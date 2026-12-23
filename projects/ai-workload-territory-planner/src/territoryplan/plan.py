"""Territory rules: target list, quarter coverage, play fit, consumption sizing and stage gates."""
from .db import Store

TARGET_SQL = """SELECT *, footprint_points + data_points + sponsor_points + timing_points AS score
FROM target_accounts
ORDER BY score DESC, name"""

PIPELINE_SQL = """SELECT o.quarter, s.position, s.name AS stage, COUNT(*) AS deals,
       SUM(o.annual_value) AS value, SUM(o.annual_value * s.weight) AS weighted
FROM opportunities o JOIN stages s ON s.position = o.stage
GROUP BY o.quarter, s.position, s.name
ORDER BY o.quarter, s.position"""

CHECKS = {
    "pain": "Business problem agreed with the customer",
    "account_exec": "Account Executive on the deal",
    "economic_buyer": "Economic buyer met",
    "success_criteria": "Success criteria written down",
    "sales_engineer": "Sales Engineer assigned",
    "security_review": "Security review passed",
    "field_cto": "Field CTO briefed",
}
# What must be true to enter a stage.
GATES = {
    2: ["pain", "account_exec"],
    3: ["economic_buyer", "success_criteria", "sales_engineer"],
    4: ["security_review"],
    5: [],
}
FIELD_CTO_FROM = 150_000


def tier(score: int) -> str:
    return "A" if score >= 70 else "B" if score >= 50 else "C"


def fit(account_signals: str, needs: str) -> tuple[int, list[str]]:
    have, want = set(account_signals.split(",")), needs.split(",")
    hit = [w for w in want if w in have]
    return round(100 * len(hit) / len(want)), hit


def size(play: dict, units: int, price_per_credit: float) -> dict:
    tokens = units * play["tokens_per_unit"]
    model = tokens / 1_000_000 * play["credits_per_million"]
    # Forecasting is compute bound, so its base load grows with the number of series.
    base = play["base_credits"] * (units / play["default_units"] if not play["tokens_per_unit"] else 1)
    credits = round(model + base)
    return {"units": units, "tokens_per_month": tokens, "model_credits": round(model), "other_credits": round(base),
            "credits_per_month": credits, "price_per_credit": price_per_credit,
            "annual_value": round(credits * price_per_credit * 12, -2)}


def missing_for(opp: dict, stage: int) -> list[str]:
    need = [k for s, keys in GATES.items() if s <= stage for k in keys]
    if stage >= 3 and opp["annual_value"] >= FIELD_CTO_FROM:
        need.append("field_cto")
    return [CHECKS[k] for k in need if not opp[k]]


def targets(db: Store) -> list[dict]:
    opps = {r["account_id"]: r for r in db.rows(
        "SELECT o.account_id, s.name AS stage, p.name AS play, o.annual_value, o.quarter FROM opportunities o "
        "JOIN stages s ON s.position = o.stage JOIN plays p ON p.id = o.play_id")}
    out = db.rows(TARGET_SQL)
    for a in out:
        a["tier"] = tier(a["score"])
        a["opportunity"] = opps.get(a["id"])
    return out


def plays_for(db: Store, account_id: str) -> list[dict]:
    signals = db.rows("SELECT signals FROM accounts WHERE id = ?", account_id)[0]["signals"]
    out = []
    for p in db.rows("SELECT * FROM plays"):
        pct, hit = fit(signals, p["needs"])
        p["fit"], p["because"] = pct, hit
        p["questions"] = p["questions"].split("|")
        out.append(p)
    return sorted(out, key=lambda p: -p["fit"])


def quarter(db: Store) -> dict:
    s = db.rows("SELECT * FROM settings")[0]
    rows = db.rows(PIPELINE_SQL)
    now = [r for r in rows if r["quarter"] == s["quarter"]]
    won = sum(r["value"] for r in now if r["position"] == 5)
    open_value = sum(r["value"] for r in now if r["position"] < 5)
    weighted = sum(r["weighted"] for r in now if r["position"] < 5)
    gap = max(0, s["quarter_target"] - won)
    needed = max(0, s["coverage_goal"] * gap - open_value)
    return {**s, "won": won, "open": open_value, "forecast": won + weighted, "gap": gap,
            "coverage": round(open_value / gap, 2) if gap else None, "new_pipeline_needed": needed,
            "stages": rows}
