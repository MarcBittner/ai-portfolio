"""The four invented agency feeds. Each delivery is one hour of data."""

ZONES = [
    ("Harbour East", 2100),
    ("Lakeside", 1400),
    ("North Ridge", 1800),
    ("Old Town", 3200),
    ("Westfield", 2600),
]
HOURS = ["08:00", "09:00", "10:00", "11:00"]
RENAMED_AT = "10:00"
PSI_TO_KPA = 6.894757

CONTRACTS = {
    "pressure": ("Water utility sensors", "IoT telemetry", ["sensor_id", "zone", "reading_at", "psi"]),
    "service_requests": ("City 311 line", "REST API (JSON)",
                         ["ticket_id", "zone", "category", "opened_at", "caller_name", "caller_phone"]),
    "work_orders": ("Public works", "Legacy CSV export", ["order_id", "zone", "order_status", "opened_on"]),
}

# psi for the two sensors of each zone, per hour
_PRESSURE = {
    "Harbour East": [(61, 60), (33, 31), (30, 29), (34, 33)],
    "Lakeside": [(58, 57), (58, 56), (57, 57), (58, 57)],
    "North Ridge": [(64, 63), (63, 63), (62, 63), (63, 62)],
    "Old Town": [(36, 35), (35, 34), (37, 36), (44, 45)],
    "Westfield": [(59, 60), (58, 59), (28, 27), (26, 27)],
}

_CALLS = {
    "08:00": [("T-1001", "Old Town", "Leak or burst", "Dana Reyes", "555-0142"),
              ("T-1002", "Lakeside", "Streetlight out", "Sam Okafor", "555-0177")],
    "09:00": [("T-1003", "Harbour East", "Leak or burst", "Priya Nair", "555-0119"),
              ("T-1004", "Harbour East", "Leak or burst", "Luis Ortega", "555-0163"),
              ("T-1003", "Harbour East", "Leak or burst", "Priya Nair", "555-0119"),
              ("T-1005", "Harbor E.", "Leak or burst", "Mei Tan", "555-0135")],
    "10:00": [("T-1006", "Westfield", "Leak or burst", "Omar Haddad", "555-0108"),
              ("T-1007", "Westfield", "Leak or burst", "Ana Kovac", "555-0191")],
    "11:00": [("T-1008", "North Ridge", "Pothole", "Jon Bell", "555-0150")],
}

_ORDERS = {
    "08:00": [("W-501", "Old Town", "OPEN", "20/12/2026"), ("W-498", "Lakeside", "CLOSED", "18/12/2026")],
    "09:00": [("W-502", "North Ridge", "CLOSED", "12-21-2026")],
    "10:00": [("W-503", "Lakeside", "CLOSED", "21/12/2026")],
    "11:00": [("W-501", "Old Town", "CLOSED", "20/12/2026")],
}


def batch(feed: str, hour: str) -> list[dict]:
    """Rows exactly as the agency sends them, under the agency's own column names."""
    i = HOURS.index(hour)
    if feed == "service_requests":
        names = ["ticket_id", "zone", "category", "caller_name", "caller_phone"]
        return [dict(zip(names, r), opened_at=f"2026-12-21 {hour}") for r in _CALLS[hour]]
    if feed == "work_orders":
        return [dict(zip(["order_id", "zone", "order_status", "opened_on"], r)) for r in _ORDERS[hour]]
    rows = []
    for zone, readings in _PRESSURE.items():
        code = "".join(w[0] for w in zone.split()) if " " in zone else zone[:2].upper()
        for n, psi in enumerate(readings[i], 1):
            rows.append({"sensor_id": f"PS-{code}{n}", "zone": zone, "reading_at": f"2026-12-21 {hour}", "psi": psi})
    if hour == "09:00":
        rows.append(dict(rows[2]))
        rows.append({"sensor_id": "PS-NR9", "zone": "North Ridge", "reading_at": "2026-12-21 09:00", "psi": 999})
    if i >= HOURS.index(RENAMED_AT):
        for r in rows:
            r["pressure_kpa"] = round(r.pop("psi") * PSI_TO_KPA, 1)
    return rows
