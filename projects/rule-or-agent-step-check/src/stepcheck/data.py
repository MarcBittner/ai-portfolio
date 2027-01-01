"""The made-up log: 600 items from six months, each with what was decided at every step."""

import random
from datetime import date, datetime, time, timedelta

ITEMS = 600
SEED = 20
CHANGE_AT = 330
VALUES = [50, 150, 300, 900, 1500, 2500, 3500, 4500, 6000, 8000, 12000, 18000]
CATEGORIES = ["vehicle", "machinery", "office furniture", "electronics", "kitchen equipment"]
# id, who, hands-on minutes, days of waiting before it, items decided a second time, how many of those differ
STEPS = [
    ("channel", "Dana", 11, 0.4, 60, 1),
    ("approve", "Luis", 4, 2.6, 60, 0),
    ("grade", "Sam", 9, 1.1, 60, 1),
    ("minimum", "Priya", 3, 0.8, 60, 9),
    ("visit", "Marco", 2, 1.5, 60, 1),
    ("export", "Sam", 6, 0.5, 12, 0),
    ("split", "Priya", 2, 0.3, 60, 0),
]
SECOND = {"Dana": "Priya", "Luis": "Dana", "Sam": "Marco", "Priya": "Dana", "Marco": "Sam"}
# Seller notes by condition grade, for goods with an engine or motor and for goods without.
MOTOR = ("vehicle", "machinery", "kitchen equipment")
MOTOR_NOTES = {
    "A": ["Used daily until last week, no faults.", "Serviced in spring, everything works."],
    "B": ["Scratches on the left side, works fine.", "A side panel is dented, runs well."],
    "C": ["Runs, but leaks when cold.", "Worked until the motor started grinding."],
}
PLAIN_NOTES = {
    "A": ["Kept indoors, looks close to new.", "Barely used, no marks on it."],
    "B": ["One corner is chipped, otherwise sound.", "Small dent at the back, nothing else."],
    "C": ["Stored outside, parts are swollen.", "Cracked across, needs repair before use."],
}
REASONS = [
    "Looked at the photos and the note, thought about who buys this kind of thing, and went with the usual way.",
    ("The seller asked for a quick sale and the note is long, but in the end the size of the lot and the money "
     "settle it."),
    "Talked it over at the desk; there is a lot to say about this one, yet it is handled like others of its price.",
]


def pick(rng, indexes, count):
    return set(rng.sample(list(indexes), count))


def generate():
    rng = random.Random(SEED)
    first = date(2026, 6, 1)
    items = []
    for i in range(ITEMS):
        category = rng.choices(CATEGORIES, [24, 20, 22, 20, 14])[0]
        weights = [2, 2, 5, 6, 8, 10, 10, 11, 14, 13, 11, 8] if category == "vehicle" else [
            10, 11, 13, 12, 11, 10, 8, 7, 6, 5, 4, 3]
        grade = rng.choices("ABC", [3, 5, 2])[0]
        received = datetime.combine(first + timedelta(days=i * 183 // ITEMS), time(9)) + timedelta(minutes=i % 60)
        items.append({"case_id": f"R-{1001 + i}", "received_at": received, "category": category,
                      "value_usd": rng.choices(VALUES, weights)[0], "quantity": rng.choice([1, 1, 2, 5, 10, 25]),
                      "age_years": rng.choice([1, 3, 5, 8, 12]), "powers_on": rng.choice(["yes", "yes", "no"]),
                      "note": rng.choice((MOTOR_NOTES if category in MOTOR else PLAIN_NOTES)[grade]), "grade": grade})
        if category == "office furniture":
            items[-1]["powers_on"] = "no motor"
    # Two items with the same form and different notes, so the note is what tells them apart.
    items[451].update({k: items[450][k] for k in ("category", "value_usd", "quantity", "age_years", "powers_on")})
    for i, grade, note in ((450, "A", MOTOR_NOTES["A"][1]), (451, "C", MOTOR_NOTES["C"][0])):
        items[i].update(category="machinery", value_usd=3500, powers_on="yes", grade=grade, note=note)

    older, newer = range(400), range(400, ITEMS)
    sealed = [i for i, x in enumerate(items) if x["category"] == "vehicle" and x["value_usd"] > 5000]
    dear = [i for i, x in enumerate(items) if x["value_usd"] >= 12000]
    flips = {
        "channel": pick(rng, [i for i in sealed if i < 400], 6) | pick(rng, [i for i in sealed if i >= 400], 4),
        "approve": pick(rng, [i for i in dear if i < 400], 3) | pick(rng, [i for i in dear if i >= 400], 1),
        "minimum": pick(rng, older, 24) | pick(rng, newer, 12),
        "visit": pick(rng, range(400, 520), 1),
        "split": pick(rng, newer, 1),
    }
    export = {5 + i * ITEMS // 36 for i in range(36)}

    def decide(step, i):
        item, flipped = items[i], i in flips.get(step, ())
        value = item["value_usd"]
        if step == "channel":
            if value < 200:
                return "pallet sale"
            if item["category"] == "vehicle" and value > 5000:
                return "online auction" if flipped else "sealed bid"
            return "online auction"
        if step == "approve":
            return "send back" if flipped else "approve"
        if step == "grade":
            return item["grade"]
        if step == "minimum":
            return "yes" if (value > 3000) != flipped else "no"
        if step == "visit":
            return "visit" if (value > (2000 if i < CHANGE_AT else 5000)) != flipped else "no visit"
        if step == "split":
            return "split" if (item["quantity"] >= 10) != flipped else "whole"
        return "papers needed" if value > 3000 else "clear"

    others = {"channel": ["online auction", "sealed bid"], "grade": ["A", "B"], "minimum": ["yes", "no"],
              "visit": ["visit", "no visit"]}
    events, doubles = [], []
    for i, item in enumerate(items):
        clock = item["received_at"]
        for step, who, minutes, wait, _, _ in STEPS:
            if step == "export" and i not in export:
                continue
            started = clock + timedelta(days=wait * rng.uniform(0.6, 1.4))
            clock = started + timedelta(minutes=minutes * rng.uniform(0.7, 1.3))
            reason = rng.choice(REASONS) if step == "channel" else ""
            events.append((item["case_id"], step, started, clock, who, decide(step, i), reason))
    for step, who, _, _, count, differ in STEPS:
        pool = sorted(export) if step == "export" else range(ITEMS)
        chosen = sorted(rng.sample(list(pool), count))
        changed = pick(rng, chosen, differ)
        for i in chosen:
            decision = decide(step, i)
            if i in changed:
                decision = next(o for o in others[step] if o != decision)
            doubles.append((items[i]["case_id"], step, SECOND[who], decision))
    return items, events, doubles
