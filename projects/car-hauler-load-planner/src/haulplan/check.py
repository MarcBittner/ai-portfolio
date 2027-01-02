"""The second program: adds up every load of a plan again, from the raw files.

It imports nothing from the rest of the package, so a wrong sum in the planner is not repeated here.
"""

import json
import math
from pathlib import Path

HERE = Path(__file__).parent / "data"
TRUCK = json.loads((HERE / "truck.json").read_text())
KINDS = json.loads((HERE / "kinds.json").read_text())
PLACE = {p["place"]: p for p in TRUCK["places"]}
AXLE_NAMES = {"front": "front axle", "middle": "middle axles", "rear": "rear axles"}


def _load(truck_no, places, cars, dealers):
    """Sums and problems for one truck."""
    problems = []
    said = f"Truck {truck_no}"
    on = {}
    for spot, stock in places.items():
        spot = int(spot)
        if spot not in PLACE:
            problems.append(f"{said}: there is no place {spot}.")
        elif stock not in cars:
            problems.append(f"{said}: there is no car {stock} in the yard.")
        else:
            on[spot] = cars[stock]
    sums = {axle: TRUCK["empty"][axle] * 100 for axle in AXLE_NAMES}
    total = sum(TRUCK["empty"].values())
    for spot, car in on.items():
        size = KINDS[car["kind"]]
        place = PLACE[spot]
        total += size["weight"]
        for axle, share in zip(AXLE_NAMES, place["share"]):
            sums[axle] += share * size["weight"]
        for key, word in (("length", "too long"), ("height", "too high"), ("weight", "too heavy")):
            if size[key] > place[key]:
                problems.append(f"{said}: car {car['id']} is {word} for place {spot}.")
        if car.get("hold"):
            problems.append(f"{said}: car {car['id']} is on hold.")
        if not dealers[car["dealer"]]["open"]:
            problems.append(f"{said}: dealer {car['dealer']} takes no delivery today.")
        for other in place["first_empty"]:
            # The car in `other` must be gone when this one leaves.
            if other in on and dealers[on[other]["dealer"]]["miles"] > dealers[car["dealer"]]["miles"]:
                problems.append(f"{said}: car {car['id']} is stuck behind car {on[other]['id']}.")
    for axle, name in AXLE_NAMES.items():
        if sums[axle] > TRUCK["limit"][axle] * 100:
            over = math.ceil(sums[axle] / 100 - TRUCK["limit"][axle])
            problems.append(f"{said}: the {name} carry {over:,} pounds too much.")
    if total > TRUCK["limit"]["gross"]:
        problems.append(f"{said}: the whole truck is {total - TRUCK['limit']['gross']:,} pounds too heavy.")

    stops = sorted({car["dealer"] for car in on.values()}, key=lambda d: dealers[d]["miles"])
    if len(stops) > 3:
        problems.append(f"{said}: more than three dealers.")
    if len({dealers[d]["direction"] for d in stops}) > 1:
        problems.append(f"{said}: dealers in two directions.")
    miles = max((dealers[d]["miles"] for d in stops), default=0)
    drive = math.ceil(miles * 60 / TRUCK["speed_mph"])
    pause = TRUCK["break_minutes"] if drive > TRUCK["break_after_minutes"] else 0
    duty = TRUCK["loading_minutes"] + drive + pause + TRUCK["stop_minutes"] * len(stops)
    if drive > TRUCK["max_drive_minutes"] or duty > TRUCK["max_duty_minutes"]:
        problems.append(f"{said}: the last dealer is too far for one day.")
    return {
        "total": total,
        # Rounded up, so a load one hundredth over never reads as on the limit.
        "axles": {axle: -(-value // 100) for axle, value in sums.items()},
        "stops": stops,
        "miles": miles,
        "drive": drive,
        "pause": pause,
        "cost": miles * 2 * TRUCK["dollars_per_mile"] + len(stops) * TRUCK["dollars_per_stop"],
        "cars": len(on),
        "problems": problems,
    }


def check(yard, plan):
    """plan: [{"truck": 1, "places": {"3": "S-101"}}]."""
    cars = {c["id"]: c for c in yard["cars"]}
    ready = {t["id"] for t in yard["trucks"] if t["ready"]}
    problems, loads, used, trucks = [], {}, set(), set()
    for entry in plan:
        number = entry["truck"]
        if number not in ready:
            problems.append(f"Truck {number} is not ready today.")
        if number in trucks:
            problems.append(f"Truck {number} is in the plan twice.")
        trucks.add(number)
        for stock in entry["places"].values():
            if stock in used:
                problems.append(f"Car {stock} is in the plan twice.")
            used.add(stock)
        loads[number] = _load(number, entry["places"], cars, yard["dealers"])
        problems += loads[number]["problems"]
    left = [c for c in yard["cars"] if c["id"] not in used]
    late = [c["id"] for c in left if c["promised"] <= yard["date"]]
    return {
        "problems": problems,
        "loads": loads,
        "cars": len(used),
        "late": late,
        "cost": sum(load["cost"] for load in loads.values()),
    }
