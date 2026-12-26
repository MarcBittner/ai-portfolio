"""Invented contracts, parts, calls and past decisions."""
import re
from datetime import date, timedelta

# guide: hours in the labor guide; list: list price in cents; wear: covered only together with the named part.
PARTS = {
    "water_pump": {"name": "Water pump", "guide": 2.6, "list": 20500, "group": "powertrain"},
    "timing_belt": {"name": "Timing belt", "guide": 3.8, "list": 9600, "group": "wear", "with": "water_pump"},
    "brake_pads": {"name": "Brake pads", "guide": 1.2, "list": 14000, "group": "maintenance"},
    "transmission": {"name": "Transmission", "guide": 9.5, "list": 295000, "group": "powertrain"},
    "engine": {"name": "Engine", "guide": 14.0, "list": 420000, "group": "powertrain"},
    "turbocharger": {"name": "Turbocharger", "guide": 5.2, "list": 198000, "group": "powertrain"},
    "alternator": {"name": "Alternator", "guide": 1.4, "list": 38900, "group": "electrical"},
    "ac_compressor": {"name": "AC compressor", "guide": 2.3, "list": 45500, "group": "climate"},
    "wiper_motor": {"name": "Wiper motor", "guide": 0.8, "list": 16500, "group": "electrical"},
}
# Hours that both guide times contain, because the same covers come off once.
OVERLAP = {frozenset(("water_pump", "timing_belt")): 1.9}

PLANS = {
    "Powertrain": {"covers": {"powertrain"}, "text": "Powertrain plan. It lists: "
                   + ", ".join(p["name"].lower() for p in PARTS.values() if p["group"] == "powertrain")},
    "Full coverage": {"covers": {"powertrain", "electrical", "climate"},
                      "text": "Full coverage plan. It pays every part except wear and maintenance items"},
}

# number: plan, vehicle, vin8, days since start, term in days, odometer at start, odometer limit, last odometer on file
_CONTRACTS = {
    "VSC-20418": ("Powertrain", "2019 sedan, 2.5 L", "K5204418", 900, 1460, 52300, 100000, 91870),
    "VSC-31077": ("Powertrain", "2017 pickup, 3.6 L", "H7310772", 1100, 1460, 48900, 100000, 96400),
    "VSC-44190": ("Full coverage", "2021 crossover, 1.5 L turbo", "M1441903", 500, 1825, 33100, 120000, 55240),
    "VSC-38266": ("Full coverage", "2018 minivan, 3.5 L", "J8382664", 700, 1460, 49800, 125000, 71900),
    "VSC-50211": ("Full coverage", "2020 sedan, 2.0 L", "L0502117", 420, 1460, 40100, 110000, 58800),
    "VSC-60034": ("Full coverage", "2019 crossover, 2.4 L", "K9600345", 18, 1460, 66020, 126000, 66020),
    "VSC-52840": ("Powertrain", "2018 sedan, 2.5 L", "J2528401", 800, 1460, 47700, 100000, 80150),
    "VSC-57719": ("Powertrain", "2019 hatchback, 2.0 L", "K3577190", 610, 1460, 51000, 100000, 79900),
    "VSC-55102": ("Powertrain", "2020 pickup, 2.7 L", "L6551028", 390, 1460, 38000, 100000, 60500),
    "VSC-59463": ("Powertrain", "2017 sedan, 2.4 L", "H4594631", 950, 1460, 60300, 110000, 92000),
}


def contract(number: str | None, today: date) -> dict | None:
    if number not in _CONTRACTS:
        return None
    plan, vehicle, vin8, ago, term, start_odo, limit, last = _CONTRACTS[number]
    start = today - timedelta(days=ago)
    return {"number": number, "plan": plan, "plan_text": PLANS[plan]["text"], "vehicle": vehicle, "vin8": vin8,
            "start": start, "end": start + timedelta(days=term), "start_odometer": start_odo, "max_odometer": limit,
            "last_odometer": last, "status": "active", "deductible": 10000, "rate_cap": 15000,
            "vehicle_value": 980000, "paid_to_date": 0}


OPENING = "Claims line. Contract number, last eight of the VIN and your repair order, please."
FOUND = "What did you find, and what is the mileage?"
NEEDS = "What does the repair need, and what is your labor rate?"
STARTED = "Has any work started?"


def _call(cid, title, number, order, found, needs, started="Not yet. We are waiting for you.", **more):
    vin = _CONTRACTS[number][2]
    turns = [("Worker", OPENING), ("Shop", f"Contract {number}, VIN ending {vin}. Repair order {order}."),
             ("Worker", FOUND), ("Shop", found), ("Worker", NEEDS), ("Shop", needs), ("Worker", STARTED),
             ("Shop", started)]
    return {"id": cid, "title": title, "contract": number, "replies": {}, **more,
            "turns": [{"who": who, "text": text} for who, text in turns]}


QUEUE = [
    _call("call-1", "Water pump, belt and brakes", "VSC-20418", "7731",
          "The water pump failed. The bearing is gone and it leaks. Mileage is just over 98,000, I think.",
          "Water pump, 3.0 hours, the part is $218.00. Timing belt while we are in there, 4.0 hours, $96.00. "
          "Brake pads are nearly gone, 1.2 hours, $140.00. Our labor rate is $165.00.",
          "Not yet. The car is on the lift and the customer is waiting.",
          replies={"odometer": ("I need the exact mileage. Can you read the odometer?",
                                "Hold on. The odometer reads 98,412.")}),
    _call("call-2", "Same repair order, second caller", "VSC-20418", "7731",
          "I am calling for my colleague about the water pump. It failed. The odometer reads 98,412.",
          "Water pump, 3.0 hours, the part is $218.00. Timing belt, 4.0 hours, $96.00. Our labor rate is $165.00."),
    _call("call-3", "Transmission near the mileage limit", "VSC-31077", "7740",
          "The transmission failed and has no third gear. The odometer reads 101,250.",
          "Transmission, 9.5 hours, $2,950.00. Our labor rate is $150.00."),
    _call("call-4", "Turbocharger, large amount", "VSC-44190", "7744",
          "The turbocharger failed, the shaft is loose. The odometer reads 61,020.",
          "Turbocharger, 5.2 hours, $1,980.00. Our labor rate is $140.00."),
    _call("call-5", "Alternator, mileage went down", "VSC-38266", "7752",
          "The alternator failed and the battery is flat. The odometer reads 61,300.",
          "Alternator, 1.4 hours, $389.00. Our labor rate is $140.00."),
]

# decided: what the human adjudicator did, and the amount in cents.
PAST = [
    _call("past-1", "Alternator", "VSC-50211", "6120", "The alternator failed. The odometer reads 63,480.",
          "Alternator, 1.4 hours, $389.00. Our labor rate is $140.00.", decided=("authorize", 48500)),
    _call("past-2", "AC compressor, new contract", "VSC-60034", "6133",
          "The AC compressor failed. The odometer reads 66,310.",
          "AC compressor, 2.3 hours, $455.00. Our labor rate is $145.00.", decided=("deny", 0)),
    _call("past-3", "Water pump and timing belt", "VSC-52840", "6141",
          "The water pump failed and leaks. The odometer reads 88,205.",
          "Water pump, 2.6 hours, $205.00. Timing belt, 3.8 hours, $96.00. Our labor rate is $150.00.",
          decided=("authorize", 116100)),
    _call("past-4", "Coolant pump, shop's own words", "VSC-57719", "6158",
          "The coolant pump failed, it is locked solid. She is sitting at 84,250.",
          "The coolant pump, 2.6 hours, $205.00. Our labor rate is $150.00.", decided=("authorize", 49500)),
    _call("past-5", "Wiper motor", "VSC-55102", "6170", "The wiper motor failed. The odometer reads 64,900.",
          "Wiper motor, 0.8 hours, $165.00. Our labor rate is $140.00.", decided=("deny", 0)),
    _call("past-6", "Engine with sludge", "VSC-59463", "6184",
          "The engine failed. It is full of sludge. The odometer reads 97,730.",
          "Engine, 14.0 hours, $4,200.00. Our labor rate is $150.00.", decided=("deny", 0)),
]


def transcript(call: dict, asked) -> list[dict]:
    turns = list(call["turns"])
    for field in asked:
        question, reply = call["replies"][field]
        turns += [{"who": "Worker", "text": question}, {"who": "Shop", "text": reply}]
    return turns


def part_in(text: str) -> str | None:
    return next((k for k, p in PARTS.items() if re.search(rf"\b{p['name']}\b", text, re.IGNORECASE)), None)
