"""Invented driver notes. Training and held-out notes come from different phrasings."""
import random

LABELS = ["delivered_ok", "access_blocked", "address_problem", "nobody_to_receive",
          "damaged_parcel", "missing_or_missorted", "weather_or_road", "safety_risk"]

ROUTES = {
    "delivered_ok": "Close the stop",
    "access_blocked": "Text customer for a gate or door code",
    "address_problem": "Address team fixes the pin before reattempt",
    "nobody_to_receive": "Schedule a reattempt",
    "damaged_parcel": "Open a claim and offer a replacement",
    "missing_or_missorted": "Trace at the sort hub",
    "weather_or_road": "Replan the route",
    "safety_risk": "Person reviews now; flag the address",
}

TRAIN = {
    "delivered_ok": ["left at front door", "handed to resident at {place}", "delivered to mailroom, photo taken",
                     "dropped on porch all good", "not damaged, left by the {place}", "customer signed, no issues",
                     "gate code worked, left at door", "dog was inside, delivered fine", "placed behind planter as asked"],
    "access_blocked": ["gate code not working", "locked lobby no buzzer answer", "cant get into building, door locked",
                       "need access code for {place}", "gated community guard refused entry", "elevator needs a fob",
                       "call box broken cant enter", "side gate chained shut"],
    "address_problem": ["no such unit number", "address does not exist on this street", "pin is wrong, house is {n} blocks away",
                        "missing apartment number", "two houses with same number", "business moved, new tenant says not here",
                        "street number not visible anywhere", "label says suite {n} but building has none"],
    "nobody_to_receive": ["business closed", "nobody home signature required", "no answer at door, adult sig needed",
                          "office shut for the day", "recipient not available to sign", "front desk unstaffed, cannot leave",
                          "shop closed early", "knocked twice, no one to verify id"],
    "damaged_parcel": ["box crushed on one corner", "package leaking", "torn open, items visible", "wet and falling apart",
                       "glass rattling inside broken", "damaged in tote, did not deliver", "meal kit ice pack burst",
                       "carton split along seam"],
    "missing_or_missorted": ["not on the truck", "scanned at hub but not in my bag", "parcel belongs to another route",
                             "got a box for a different zip", "count short by one", "tote missing from pallet",
                             "wrong sort lane, not mine", "cant find package in van"],
    "weather_or_road": ["road flooded", "street closed for construction", "ice on the hill, cannot drive up",
                        "bridge detour adding {n} minutes", "snow blocking the driveway", "police closed the block",
                        "heavy fog, road washed out", "downed tree across lane"],
    "safety_risk": ["loose dog in yard", "man threatened me at the door", "dog bit at the fence",
                    "someone following the van", "aggressive dog no leash", "exposed wire on the porch steps",
                    "resident was waving a weapon", "did not feel safe, left area"],
}

HELD_OUT = {
    "delivered_ok": ["left package by the garage", "resident took it at the door", "delivered, parcel not damaged",
                     "all good, photo of porch taken"],
    "access_blocked": ["lobby door locked and buzzer dead", "gate keypad rejects the code", "cannot enter the {place} without a fob",
                       "guard would not let me in the gate"],
    "address_problem": ["unit {n} does not exist here", "map pin on the wrong street", "apartment number missing from label",
                        "no house with this number"],
    "nobody_to_receive": ["office closed, needs signature", "no one home to sign", "shop shut when i got there",
                          "nobody answered, id check required"],
    "damaged_parcel": ["corner crushed and box torn", "bottle broken, carton leaking", "parcel soaked and split open",
                       "seam burst, items loose"],
    "missing_or_missorted": ["package not in my van", "this box is for another route", "short one parcel from the tote",
                             "scanned but cannot find it on truck"],
    "weather_or_road": ["flooded street, turned around", "construction closed the road", "icy driveway too steep to drive",
                        "tree down blocking the lane"],
    "safety_risk": ["big dog loose, would not approach", "person threatened driver", "aggressive dog at the gate",
                    "man with a weapon near the door"],
}

# The cases a release must not get wrong: each slice is gated on its own.
HARD = {
    "negation": [("box not crushed, left at door", "delivered_ok"), ("no damage, handed to resident", "delivered_ok"),
                 ("not locked today, delivered to lobby", "delivered_ok"), ("dog not loose, left at porch", "delivered_ok"),
                 ("road not closed after all, delivered", "delivered_ok"), ("nothing broken, signed for", "delivered_ok")],
    "shorthand": [("biz clsd sig req", "nobody_to_receive"), ("gate cd no wrk", "access_blocked"),
                  ("pkg dmgd leaking", "damaged_parcel"), ("pkg not on trk", "missing_or_missorted"),
                  ("apt # missing", "address_problem"), ("rd clsd detour", "weather_or_road")],
    "two problems": [("gate was locked and the box is crushed", "damaged_parcel"),
                     ("nobody home and loose dog in yard", "safety_risk"),
                     ("road flooded so parcel got wet and split open", "damaged_parcel"),
                     ("door locked, then man threatened me", "safety_risk"),
                     ("wrong zip on the box, not my route", "missing_or_missorted"),
                     ("no unit number so nobody could sign", "address_problem")],
}

# A new driver app release changes how drivers write. Used to test monitoring.
DRIFT = {
    "access_blocked": ["ACC-DENY keypad", "ACC-DENY lobby", "ACC-DENY fob rdr"],
    "address_problem": ["ADDR-BAD unit", "ADDR-BAD pin", "ADDR-BAD no num"],
    "nobody_to_receive": ["NSR at stop", "NSR adult", "NSR office"],
    "damaged_parcel": ["DMG crnr", "DMG wet", "DMG seal"],
    "missing_or_missorted": ["MSRT other rte", "MSRT short tote", "MSRT hub"],
    "delivered_ok": ["POD porch", "POD desk", "POD dock"],
}

PLACES = ["side door", "back porch", "leasing office", "loading dock", "garage"]


def fill(template, rng):
    return template.format(place=rng.choice(PLACES), n=rng.randint(2, 9))


def noisy(text, rng):
    prefix = rng.choice(["", "", "", "stop 14 ", "fyi ", "update: ", "cust ", "2nd try "])
    suffix = rng.choice(["", "", "", " pls advise", " thx", f" at {rng.randint(1, 12)}", " !!"])
    if rng.random() < 0.25:
        i = rng.randrange(len(text))
        text = text[:i] + text[i + 1:]
    return prefix + text + suffix


def raw_pool(seed=7, per_label=260):
    """What comes off the scan log: repeats, phone numbers and all."""
    rng = random.Random(seed)
    rows = []
    for label in LABELS:
        for _ in range(per_label):
            text = noisy(fill(rng.choice(TRAIN[label]), rng), rng)
            if rng.random() < 0.05:
                text += f" call 555-01{rng.randint(10, 99)}"
            rows.append((text, label))
    rows += held_out()[::12]
    rng.shuffle(rows)
    return rows


def reviewed(seed=11):
    """The small set a person has labelled: ordinary notes plus corrections of past mistakes."""
    rng = random.Random(seed)
    rows = [(noisy(fill(t, rng), rng), lab) for lab in LABELS for t in TRAIN[lab] for _ in range(4)]
    for text in ["box not torn, left at door", "no damage to carton, delivered", "gate not locked, delivered",
                 "no dog outside, left on porch", "not flooded, delivered fine", "nothing crushed, handed over",
                 "no leak, signed by resident", "lobby not locked, left in mailroom"]:
        rows.append((text, "delivered_ok"))
    for text, lab in [("biz clsd", "nobody_to_receive"), ("sig req no one", "nobody_to_receive"),
                      ("gate cd bad", "access_blocked"), ("pkg dmgd", "damaged_parcel"),
                      ("not on trk", "missing_or_missorted"), ("apt # wrong", "address_problem"),
                      ("rd clsd", "weather_or_road"), ("gate locked, box torn open", "damaged_parcel"),
                      ("door locked and dog loose", "safety_risk"), ("flooded, carton soaked", "damaged_parcel"),
                      ("no one home, man threatening", "safety_risk"), ("wrong route, wrong zip", "missing_or_missorted"),
                      ("no unit number, could not sign", "address_problem")]:
        rows += [(text, lab)] * 3
    return rows


def held_out(seed=23):
    rng = random.Random(seed)
    return [(noisy(fill(t, rng), rng), lab) for lab in LABELS for t in HELD_OUT[lab] for _ in range(3)]


def drift_day(seed=31, n=60):
    rng = random.Random(seed)
    keys = list(DRIFT)
    return [(rng.choice(DRIFT[lab]), lab) for lab in (rng.choice(keys) for _ in range(n))]


def normal_day(seed=41, n=60):
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        lab = rng.choice(LABELS)
        phrasings = HELD_OUT if rng.random() < 0.2 else TRAIN
        rows.append((noisy(fill(rng.choice(phrasings[lab]), rng), rng), lab))
    return rows
