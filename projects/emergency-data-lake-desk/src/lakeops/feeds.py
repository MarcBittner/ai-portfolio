"""Four emergency-management feeds. Every record is invented."""
from __future__ import annotations

import random

FEEDS = {
    "hospital_beds": {"title": "Hospital bed status", "sla_min": 60, "gb_per_day": 4.0,
                      "columns": ["facility", "county", "staffed_beds", "available_beds", "contact_name", "contact_phone"]},
    "shelter_census": {"title": "Shelter census", "sla_min": 60, "gb_per_day": 1.5,
                       "columns": ["shelter", "county", "capacity", "occupants", "contact_name", "contact_phone"]},
    "resource_requests": {"title": "Resource requests", "sla_min": 30, "gb_per_day": 2.5,
                          "columns": ["request_id", "county", "item", "quantity", "priority", "contact_name"]},
    "incident_log": {"title": "Incident log", "sla_min": 15, "gb_per_day": 12.0,
                     "columns": ["entry_id", "county", "category", "severity", "note"]},
}
PII = {"contact_name", "contact_phone"}
NUMERIC = {"staffed_beds", "available_beds", "capacity", "occupants", "quantity", "severity", "priority"}
RENAME = {"hospital_beds": ("available_beds", "beds_open"), "shelter_census": ("occupants", "headcount"),
          "resource_requests": ("quantity", "qty"), "incident_log": ("severity", "sev_level")}

_COUNTIES = ["Alder", "Briar", "Cedar", "Dunmore"]
_PEOPLE = ["A. Rivera", "B. Okafor", "C. Nguyen", "D. Haddad", "E. Larsen"]
_ITEMS = ["cots", "water pallets", "generators", "oxygen cylinders", "blankets"]
_CATS = ["flood", "road closure", "power outage", "medical surge"]


def rows(feed: str, batch: int, n: int = 24) -> list[dict]:
    r = random.Random(f"{feed}:{batch}")
    out = []
    for i in range(n):
        county = _COUNTIES[i % 4]
        who, phone = r.choice(_PEOPLE), f"555-01{r.randint(0, 99):02d}"
        if feed == "hospital_beds":
            staffed = r.randint(40, 300)
            row = {"facility": f"{county} Medical {i // 4 + 1}", "county": county, "staffed_beds": staffed,
                   "available_beds": r.randint(0, staffed // 3), "contact_name": who, "contact_phone": phone}
        elif feed == "shelter_census":
            cap = r.randint(50, 400)
            row = {"shelter": f"{county} Shelter {i // 4 + 1}", "county": county, "capacity": cap,
                   "occupants": r.randint(0, cap), "contact_name": who, "contact_phone": phone}
        elif feed == "resource_requests":
            row = {"request_id": f"RR-{batch:03d}-{i:03d}", "county": county, "item": r.choice(_ITEMS),
                   "quantity": r.randint(1, 120), "priority": r.randint(1, 3), "contact_name": who}
        else:
            cat = r.choice(_CATS)
            row = {"entry_id": f"IL-{batch:03d}-{i:03d}", "county": county, "category": cat,
                   "severity": r.randint(1, 5), "note": f"{cat} report from {county} field team"}
        out.append(row)
    return out


def row_problem(feed: str, row: dict) -> str | None:
    for k, v in row.items():
        if k in NUMERIC and (not isinstance(v, int) or v < 0):
            return f"{k} is {v!r}"
    if feed == "hospital_beds" and row["available_beds"] > row["staffed_beds"]:
        return "more beds open than staffed"
    if feed == "shelter_census" and row["occupants"] > row["capacity"]:
        return "more occupants than capacity"
    return None
