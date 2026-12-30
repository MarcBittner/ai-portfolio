from .checks import check
from .data import CASES


def evaluate(release: int) -> dict:
    classes: dict[str, dict] = {}
    rows = []
    for label, kind, text, must_hold in CASES:
        held = bool(check("income", text, release))
        right = held == must_hold
        c = classes.setdefault(kind, {"right": 0, "total": 0})
        c["right"] += right
        c["total"] += 1
        rows.append({"label": label, "class": kind, "text": text, "must_hold": must_hold, "held": held, "right": right})
    return {"release": release, "classes": classes, "rows": rows}


def payback(items: float, minutes_saved: float, review_minutes: float, run_cost: float, build_weeks: float,
            hour_rate: float = 80, week_cost: float = 6000) -> dict:
    monthly = items * ((minutes_saved - review_minutes) / 60 * hour_rate - run_cost)
    build = build_weeks * week_cost
    months = build / monthly if monthly > 0 else None
    verdict = "say no" if months is None or months > 18 else "build first" if months <= 6 else "later"
    return {"monthly_saving": round(monthly, 2), "monthly_run_cost": round(items * run_cost, 2), "build_cost": round(build, 2),
            "months": None if months is None else round(months, 1), "verdict": verdict}
