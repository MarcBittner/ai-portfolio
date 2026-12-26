"""What a denied claim is worth to work today, and which ones fit the hours a biller has.

Nothing here is stored. Bucket, value and order are read from the claim, the payer's appeal
window and the practice's own overturn counts every time the board is drawn.
"""
from datetime import date

DEADLINE_DAYS = 5

BUCKET_TEXT = {
    "expired": "Appeal window closed",
    "not_workable": "Contractual, no appeal has ever been overturned",
    "negative": "Costs more biller time than it returns",
    "deadline": f"Appeal window closes within {DEADLINE_DAYS} days",
    "workable": "Worth working",
}


def overturn_rate(code: dict) -> float:
    worked = code["appeals_worked"]
    return code["appeals_overturned"] / worked if worked else 0.0


def days_left(claim: dict, payer: dict, today: date) -> int:
    return (claim["denial_date"] - today).days + payer["appeal_window_days"]


def score(claim: dict, payer: dict, code: dict, today: date, biller_cents_per_hour: int) -> dict:
    """Bucket, expected recovery in cents and dollars recovered per biller hour."""
    left = days_left(claim, payer, today)
    rate = overturn_rate(code)
    minutes = code["minutes"]
    work_hours = minutes / 60
    expected = claim["allowed_cents"] * rate - work_hours * biller_cents_per_hour
    if left <= 0:
        bucket = "expired"
    elif rate == 0.0:
        bucket = "not_workable"
    elif expected <= 0:
        bucket = "negative"
    elif left <= DEADLINE_DAYS:
        bucket = "deadline"
    else:
        bucket = "workable"
    reason = BUCKET_TEXT[bucket]
    if bucket == "expired":
        reason = f"{-left} days past the appeal window, write off {claim['allowed_cents'] / 100:,.2f}"
    elif bucket == "deadline":
        reason = f"{left} day(s) of appeal window left"
    elif bucket == "negative":
        reason = (f"{round(expected) / 100:,.2f} expected: {minutes} min of work at"
                  f" {biller_cents_per_hour / 100:,.2f} per hour costs more than the claim returns")
    elif bucket == "not_workable":
        reason = f"0 of {code['appeals_worked']} appeals on {claim['carc']} were ever overturned"
    return {
        "days_left": left,
        "bucket": bucket,
        "bucket_reason": reason,
        "overturn_rate": round(rate, 4),
        "appeals_worked": code["appeals_worked"],
        "appeals_overturned": code["appeals_overturned"],
        "minutes": minutes,
        "fix_class": code["fix_class"],
        "expected_cents": round(expected),
        "yield_cents_per_hour": round(expected / work_hours) if work_hours else 0,
    }


def order(scored: list[dict]) -> list[dict]:
    """Today's list, top first: closing appeal windows, then dollars per biller hour."""
    deadline, workable = _order(scored)
    return deadline + workable


def _order(scored: list[dict]) -> tuple[list[dict], list[dict]]:
    deadline = sorted((c for c in scored if c["bucket"] == "deadline"),
                      key=lambda c: (c["days_left"], -c["expected_cents"]))
    workable = sorted((c for c in scored if c["bucket"] == "workable"),
                      key=lambda c: -c["yield_cents_per_hour"])
    return deadline, workable


def plan(scored: list[dict], hours_available: float) -> dict:
    """The list is worked from the top down. The plan is how far the hours reach.

    Closing appeal windows come first, then the best dollars per biller hour. The plan stops at
    the first claim that no longer fits, so adding hours only ever adds claims to the same list.
    """
    ordered = order(scored)
    budget = round(hours_available * 60)
    chosen: list[dict] = []
    for claim in ordered:
        if claim["minutes"] > budget:
            break
        chosen.append(claim)
        budget -= claim["minutes"]
    left_over = ordered[len(chosen):]
    skipped_deadline = [c for c in left_over if c["bucket"] == "deadline"]
    minutes_used = sum(c["minutes"] for c in chosen)
    out = {
        "hours_available": hours_available,
        "claim_ids": [c["id"] for c in chosen],
        "claims_selected": len(chosen),
        "minutes_used": minutes_used,
        "minutes_idle": round(hours_available * 60) - minutes_used,
        "next_claim_minutes": left_over[0]["minutes"] if left_over else 0,
        "expected_cents": sum(c["expected_cents"] for c in chosen),
        "left_cents": sum(c["expected_cents"] for c in left_over),
        "left_claims": len(left_over),
        "expiring_unworked_claims": len(skipped_deadline),
        "expiring_unworked_cents": sum(c["expected_cents"] for c in skipped_deadline),
    }
    out["advice"] = advice(out)
    return out


def money(cents: int) -> str:
    return f"${cents / 100:,.0f}"


def advice(p: dict) -> str:
    tail = ""
    if p["next_claim_minutes"] and p["minutes_idle"]:
        tail = (f" {p['minutes_idle']} min are left over and the next claim on the list needs"
                f" {p['next_claim_minutes']} min.")
    if not p["claims_selected"]:
        if not p["next_claim_minutes"]:
            return "There is no claim left to work."
        return (f"These hours do not reach the first claim, which needs"
                f" {p['next_claim_minutes']} min.")
    head = (f"{p['claims_selected']} claims fill {p['minutes_used'] // 60} h {p['minutes_used'] % 60} min"
            f" and are worth {money(p['expected_cents'])} after the biller's time.")
    if p["expiring_unworked_claims"]:
        return (f"{head} {p['expiring_unworked_claims']} claims worth"
                f" {money(p['expiring_unworked_cents'])} lose their appeal window within"
                f" {DEADLINE_DAYS} days and do not fit. Add hours or they are gone.{tail}")
    if p["left_claims"]:
        return (f"{head} {p['left_claims']} claims worth {money(p['left_cents'])} wait for"
                f" tomorrow, none closing within {DEADLINE_DAYS} days.{tail}")
    return f"{head} Nothing workable is left."
