"""Health signals, motion routing and the weekly plan for human hours."""

LANES = {
    "person": "Person takes it",
    "approve": "Agent drafts, person approves",
    "auto": "Agent handles",
    "watch": "No action",
}
HOURS = {"sponsor": 2.5, "renewal": 3.0, "risk": 2.0, "expansion": 1.5}


def activation(account: dict) -> float:
    return account["weekly_active"][-1] / account["seats"]


def signals(a: dict) -> list[dict]:
    found = []

    def add(code, kind, points, text, say=None):
        """`text` is for the team; `say` is the only wording a customer may see."""
        found.append({"code": code, "kind": kind, "points": points, "text": text, "say": say})

    weeks = a["weekly_active"]
    before, after = sum(weeks[:2]) / 2, sum(weeks[-2:]) / 2
    if after < 0.8 * before:
        add("falling", "risk", 30, f"Weekly active users fell from {weeks[0]} to {weeks[-1]} over 8 weeks",
            f"Weekly active users went from {weeks[0]} to {weeks[-1]} over the last 8 weeks")
    if activation(a) < 0.35:
        add("low", "risk", 20, f"Only {weeks[-1]} of {a['seats']} seats were active last week",
            f"{weeks[-1]} of your {a['seats']} seats were active last week")
    if a["sponsor_left"]:
        add("sponsor", "risk", 35, "The executive sponsor has left")
    if a["open_tickets"] >= 5:
        add("tickets", "risk", 15, f"{a['open_tickets']} support tickets are open",
            f"You have {a['open_tickets']} support tickets open and I am following them")
    if found and a["renewal_days"] <= 90:
        add("renewal", "risk", 15, f"Renewal is in {a['renewal_days']} days",
            f"Your renewal is {a['renewal_days']} days away")
    if activation(a) >= 0.88:
        add("seats", "growth", 0, f"{weeks[-1]} of {a['seats']} seats are in use, so there is room to add seats",
            f"{weeks[-1]} of your {a['seats']} seats are in use, so you are close to full")
    if activation(a) >= 0.55 and "API" not in a["products"]:
        add("api", "growth", 0, "Heavy seat use with no API use yet",
            "Your teams use the assistant heavily and have not tried the API yet")
    if activation(a) >= 0.55 and "Coding agent" not in a["products"]:
        add("coding", "growth", 0, "Heavy seat use and the coding agent is not switched on",
            "The coding agent is not switched on for your developers yet")
    return found


def triage(a: dict) -> dict:
    found = signals(a)
    codes = {s["code"] for s in found}
    risk = min(100, sum(s["points"] for s in found))
    growth = sum(s["kind"] == "growth" for s in found)
    upside = round(a["arr"] * (0.25 if "seats" in codes else 0.12)) if growth else 0

    lane, motion, why = "watch", None, "Usage is steady and nothing is open."
    if "sponsor" in codes:
        lane, motion, why = "person", "sponsor", "A new sponsor relationship needs a person."
    elif "renewal" in codes and risk >= 40:
        lane, motion, why = "person", "renewal", "At risk with the renewal close. The terms conversation is judgment."
    elif risk >= 45 and a["arr"] >= 60_000:
        lane, motion, why = "person", "risk", "Several risk signals on a large account."
    elif "seats" in codes and a["arr"] >= 100_000:
        lane, motion, why = "person", "expansion", "A large account is out of seats. Pricing needs a person."
    elif risk >= 30 or (risk and a["arr"] >= 60_000):
        lane, motion, why = "approve", "risk", "A real risk, but a checked draft is enough if a person reads it."
    elif risk:
        lane, motion, why = "auto", "adoption", "Small, common gap. Send training, watch usage next week."
    elif growth and (a["arr"] >= 60_000 or "seats" in codes):
        lane, motion, why = "approve", "expansion", "An opening to grow. A person checks the ask before it goes."
    elif growth:
        lane, motion, why = "auto", "adoption", "Point the team at the unused product and watch for uptake."

    at_stake = a["arr"] if risk else upside
    urgency = 1 + max(0, 120 - a["renewal_days"]) / 120 + risk / 100
    return {
        "signals": found, "risk": risk, "upside": upside, "at_stake": at_stake, "lane": lane, "motion": motion,
        "why": why, "hours": HOURS.get(motion, 0) if lane == "person" else 0,
        "priority": round(at_stake * urgency / 1000, 1),
    }


def plan_week(rows: list[dict], hours: float) -> dict:
    """Spend the hours on the most value per hour; what does not fit is marked so it is not silently dropped."""
    queue = sorted((r for r in rows if r["lane"] == "person"), key=lambda r: (-r["priority"] / r["hours"], r["id"]))
    used, fits, over = 0.0, [], []
    for row in queue:
        if used + row["hours"] <= hours:
            used += row["hours"]
            fits.append(row["id"])
        else:
            over.append(row["id"])
    by_id = {r["id"]: r for r in queue}
    return {
        "hours": hours, "used": used, "scheduled": fits, "overflow": over,
        "covered": sum(by_id[i]["at_stake"] for i in fits),
        "uncovered": sum(by_id[i]["at_stake"] for i in over),
    }
