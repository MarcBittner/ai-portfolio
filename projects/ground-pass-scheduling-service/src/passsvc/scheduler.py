"""Deterministic contact planning: which passes carry the data, and why the others cannot."""
from . import data

MARGIN = 1.10  # spare link capacity reserved for retransmission


def overlaps(a: dict, b: dict) -> bool:
    return a["antenna"] == b["antenna"] and a["start"] < b["end"] and b["start"] < a["end"]


def plan(req: dict, booked: list[dict]) -> dict:
    usable, skipped = [], []
    for p in data.PASSES:
        if p["satellite"] != req["satellite"]:
            continue
        reason = None
        if req["band"] and p["band"] != req["band"]:
            reason = f"{p['band']}-band, request asks for {req['band']}-band"
        elif p["end"] > req["deadline"]:
            reason = f"ends {data.hhmm(p['end'])}, after the deadline"
        elif any(overlaps(p, b) for b in booked):
            reason = f"antenna {p['antenna']} is already booked for that time"
        (skipped if reason else usable).append({**p, "reason": reason} if reason else p)
    # urgent: earliest delivery. routine: fewest antenna bookings.
    if req["priority"] == "urgent":
        usable.sort(key=lambda p: p["end"])
    else:
        usable.sort(key=lambda p: (-data.capacity_gb(p), p["end"]))
    need = req["volume_gb"] * MARGIN
    contacts = []
    for p in usable:
        if need <= 1e-9:
            break
        take = min(need, data.capacity_gb(p))
        contacts.append({**p, "capacity_gb": data.capacity_gb(p), "planned_gb": round(take, 3)})
        need -= take
    contacts.sort(key=lambda p: p["start"])
    shortfall = round(max(need, 0) / MARGIN, 3)
    return {"contacts": contacts, "skipped": skipped, "feasible": shortfall <= 0, "shortfall_gb": shortfall,
            "done_by": contacts[-1]["end"] if contacts and shortfall <= 0 else None}
