"""Writes the made-up yards. The same seed gives the same yard."""

import json
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "haulplan" / "data"
TODAY = date(2027, 1, 4)
DEALERS = {"N1": ("North", 35), "N2": ("North", 95), "N3": ("North", 180), "N4": ("North", 390),
           "E1": ("East", 60), "E2": ("East", 130), "E3": ("East", 260), "S1": ("South", 45),
           "S2": ("South", 100), "S3": ("South", 120), "W1": ("West", 70), "W2": ("West", 150), "W3": ("West", 230)}
KINDS = {"small car": 10, "family car": 22, "small SUV": 22, "large SUV": 14, "pickup": 13, "van": 5,
         "electric SUV": 10, "electric pickup": 4}
# Days from today to the promised day, and how often.
PROMISE = {-4: 4, -2: 7, -1: 13, 0: 60, 1: 7, 2: 4, 3: 3, 4: 2}


# The prepared day's cars for the south are set by hand, so that the three extra cars of the page each
# meet a different answer: (kind, dealer, days from today to the promised day).
SOUTH = [("large SUV", "S3", 3), ("small SUV", "S1", 0), ("small car", "S2", -2), ("small car", "S3", 0),
         ("pickup", "S2", 0), ("large SUV", "S2", -2), ("large SUV", "S3", -2)]


def prepared():
    day = yard(20270104)
    south = [c for c in day["cars"] if c["dealer"].startswith("S") and not c["hold"]]
    for car, (kind, dealer, days) in zip(south, SOUTH):
        car.update(kind=kind, dealer=dealer, promised=(TODAY + timedelta(days=days)).isoformat())
    spare = {c["id"] for c in south[len(SOUTH):]}
    day["cars"] = [c for c in day["cars"] if c["id"] not in spare]
    return day


def pick(rng, weighted):
    return rng.choices(list(weighted), weights=list(weighted.values()))[0]


def yard(seed):
    rng = random.Random(seed)
    closed = rng.choice(["E2", "S2", "W2", "N2"])
    cars = []
    for number in range(rng.randint(58, 64)):
        cars.append({
            "id": f"Y-{101 + number}",
            "kind": pick(rng, KINDS),
            "dealer": rng.choice(list(DEALERS)),
            "promised": (TODAY + timedelta(days=pick(rng, PROMISE))).isoformat(),
            "days_in_yard": rng.randint(1, 9),
            "hold": False,
        })
    # A dealer that takes nothing today has said so, so its cars were promised for later; one was not moved.
    unmoved = [c for c in cars if c["dealer"] == closed]
    for car in unmoved[1:]:
        car["promised"] = (TODAY + timedelta(days=rng.randint(1, 4))).isoformat()
    if unmoved:
        unmoved[0]["promised"] = TODAY.isoformat()
    # Two cars on hold; the first is already late.
    late, other = rng.sample([c for c in cars if c["dealer"] != closed], 2)
    late.update(hold=True, promised=(TODAY - timedelta(days=2)).isoformat())
    other["hold"] = True
    return {
        "date": TODAY.isoformat(),
        "trucks": [{"id": n, "ready": n <= 6} for n in range(1, 8)],
        "dealers": {name: {"direction": d, "miles": miles, "open": name != closed}
                    for name, (d, miles) in DEALERS.items()},
        "cars": cars,
    }


if __name__ == "__main__":
    (DATA / "yard.json").write_text(json.dumps(prepared(), separators=(",", ":")) + "\n")
