from datetime import date, timedelta

from pydantic import BaseModel, Field

CUSTOMERS = [
    {"id": "c1", "name": "Dana Ruiz", "last_visit": "2024-12-02", "equipment": "AC Unit", "system_age": 14, "open_estimate_days": None, "do_not_text": False, "texts_30d": 0},
    {"id": "c2", "name": "Sam Okafor", "last_visit": "2023-11-02", "equipment": "Furnace", "system_age": 17, "open_estimate_days": None, "do_not_text": False, "texts_30d": 0},
    {"id": "c3", "name": "Priya Nair", "last_visit": "2025-10-20", "equipment": "Water Heater", "system_age": 9, "open_estimate_days": 6, "do_not_text": False, "texts_30d": 1},
    {"id": "c4", "name": "Marta Vega", "last_visit": "2021-01-09", "equipment": "Furnace", "system_age": 19, "open_estimate_days": None, "do_not_text": True, "texts_30d": 0},
    {"id": "c5", "name": "Lee Chen", "last_visit": "2025-11-18", "equipment": "AC Unit", "system_age": 7, "open_estimate_days": 2, "do_not_text": False, "texts_30d": 0},
    {"id": "c6", "name": "Omar Haddad", "last_visit": "2025-09-01", "equipment": "AC Unit", "system_age": 12, "open_estimate_days": 21, "do_not_text": False, "texts_30d": 3},
    {"id": "c7", "name": "Julia Brandt", "last_visit": "2024-05-15", "equipment": "Furnace", "system_age": 11, "open_estimate_days": None, "do_not_text": False, "texts_30d": 0},
]


class Settings(BaseModel):
    maintenance_months: int = Field(12, ge=3, le=36)
    estimate_followup_days: int = Field(5, ge=1, le=30)
    lapsed_months: int = Field(24, ge=6, le=72)
    replace_age_years: int = Field(15, ge=5, le=30)
    max_texts_per_30d: int = Field(2, ge=1, le=10)
    paused: list[str] = []


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + b.month - a.month - (1 if b.day < a.day else 0)


def decide(customers: list[dict], s: Settings, today: date) -> list[dict]:
    out = []
    for c in customers:
        visit = date.fromisoformat(c["last_visit"])
        since = months_between(visit, today)
        d = {"id": c["id"], "name": c["name"], "action": "wait", "reason": "", "send_on": None, "message": None}
        if c["do_not_text"]:
            d.update(action="skip", reason="Customer asked not to be texted. A person can call.")
        elif c["id"] in s.paused:
            d.update(action="skip", reason="Paused by the office. The rule would otherwise run.")
        elif c["texts_30d"] >= s.max_texts_per_30d:
            d.update(action="skip", reason=f"Already texted {c['texts_30d']} times in 30 days (limit {s.max_texts_per_30d}).")
        elif c["open_estimate_days"] is not None and c["open_estimate_days"] >= s.estimate_followup_days:
            d.update(action="contact", reason=f"Estimate has been open {c['open_estimate_days']} days (follow up after {s.estimate_followup_days}).",
                     message=f"Hi {c['name'].split()[0]}, any questions on the estimate we sent? Happy to adjust it or book a time.")
        elif c["open_estimate_days"] is not None:
            d.update(reason=f"Estimate is only {c['open_estimate_days']} days old (follow up after {s.estimate_followup_days}).",
                     send_on=(today + timedelta(days=s.estimate_followup_days - c["open_estimate_days"])).isoformat())
        elif since >= s.lapsed_months:
            d.update(action="contact", reason=f"No visit for {since} months (lapsed after {s.lapsed_months}).",
                     message=f"Hi {c['name'].split()[0]}, it has been a while. Want a free check-up on your {c['equipment'].lower()}?")
        elif c["system_age"] is not None and c["system_age"] >= s.replace_age_years and since >= s.maintenance_months:
            d.update(action="contact", reason=f"{c['equipment']} is {c['system_age']} years old (limit {s.replace_age_years}) and the last visit was {since} months ago.",
                     message=f"Hi {c['name'].split()[0]}, your {c['equipment'].lower()} is getting on in years. Want us to look at repair or replacement options?")
        elif since >= s.maintenance_months:
            d.update(action="contact", reason=f"Last visit {since} months ago (maintenance due every {s.maintenance_months}).",
                     message=f"Hi {c['name'].split()[0]}, time for your yearly {c['equipment'].lower()} tune-up. Reply with a day that works.")
        else:
            d.update(reason=f"Last visit {since} months ago. Not due until {s.maintenance_months}.",
                     send_on=_next_due(visit, s.maintenance_months))
        out.append(d)
    return out


def _next_due(visit: date, months: int) -> str:
    m = visit.month - 1 + months
    y, mo = visit.year + m // 12, m % 12 + 1
    return date(y, mo, min(visit.day, 28)).isoformat()
