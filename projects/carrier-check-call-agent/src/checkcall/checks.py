from datetime import datetime, timedelta

from checkcall.geo import miles

MAX_MPH = 60
DRIVE_HOURS = 11


def run(load: dict, city: str, eta: datetime, said_load: str, now: datetime) -> list[dict]:
    left = miles(city, load["destination"])
    detour = miles(load["origin"], city) + left - miles(load["origin"], load["destination"])
    need = left / MAX_MPH
    if need > DRIVE_HOURS:
        need += 10 * int(need // DRIVE_HOURS)
    return [
        {"name": "Same load", "ok": not said_load or said_load == load["id"],
         "detail": f"Reply names {said_load}, call was about {load['id']}" if said_load else "No other load named"},
        {"name": "City is on the lane", "ok": detour <= 150,
         "detail": f"{city} adds {detour:.0f} miles to {load['origin']} to {load['destination']}"},
        {"name": "ETA is possible", "ok": eta >= now + timedelta(hours=need),
         "detail": f"{left:.0f} miles left needs at least {need:.0f} h; ETA is {round((eta - now).total_seconds() / 3600, 1):g} h out"},
    ]
