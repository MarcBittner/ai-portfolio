"""Who covers each engagement, and where that cover is thin."""

from .data import ENGINEERS, PLACES

OFFICE_HOURS = (9, 17)


def overlap_hours(base: str, country: str) -> int:
    gap = abs(PLACES[base] - PLACES[country])
    return max(0, OFFICE_HOURS[1] - OFFICE_HOURS[0] - gap)


def cover(engagements: list[dict]) -> dict:
    people = {p["id"]: p for p in ENGINEERS}
    load = {p["id"]: p["days"] for p in ENGINEERS}
    for e in engagements:
        load[e["lead"]] += 3
    rows = []
    for e in engagements:
        lead = people[e["lead"]]
        hours = overlap_hours(lead["base"], e["country"])
        risks = []
        if lead["base"] != e["country"]:
            local = [p["name"] for p in ENGINEERS if p["base"] == e["country"]]
            risks.append(f"Lead is not in {e['country']} ({hours} shared office hours)."
                         + (f" Pair with {local[0]}, who is." if local else " Nobody on the team is."))
        if load[lead["id"]] > 5:
            risks.append(f"{lead['name']} is booked {load[lead['id']]} days in a 5 day week.")
        if "first year" in lead["strength"]:
            risks.append(f"{lead['name']} is new: set a weekly design review with a senior engineer.")
        if e["handover"]["trained"] < 2:
            risks.append("Fewer than two government engineers can run it.")
        rows.append({"id": e["id"], "title": e["title"], "country": e["country"], "lead": lead["id"],
                     "overlap_hours": hours, "risks": risks})
    roster = [{**p, "booked": load[p["id"]]} for p in ENGINEERS]
    return {"engagements": rows, "engineers": roster, "planned_team": 12}
