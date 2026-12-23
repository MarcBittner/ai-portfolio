"""Invented sample product: a handheld percussive massager at its second engineering prototype."""

PRODUCT = {"name": "Handheld percussive massager", "stage": "Engineering prototype 2", "next_gate": "Release mould tooling"}
FLOAT_DAYS = 15

# part number, part, unit cost USD, mass g
BOM = [
    ("P-101", "Brushless motor", 9.40, 218),
    ("P-102", "Battery pack, 4 cell 2500 mAh", 8.20, 196),
    ("P-103", "Control board and switches", 6.10, 48),
    ("P-104", "Housing, two halves (ABS)", 4.30, 292),
    ("P-105", "Grip sleeve", 1.20, 38),
    ("P-106", "Gearbox and reciprocating arm", 4.60, 118),
    ("P-107", "Head socket", 0.60, 16),
    ("P-108", "Trim ring and badge plate, two parts", 2.70, 36),
]

REQUIREMENTS = [
    {"id": "R1", "name": "Mass", "key": "mass", "unit": "g", "limit": 900, "rule": "max", "source": "BOM roll-up"},
    {"id": "R2", "name": "Noise at 30 cm", "key": "noise", "unit": "dBA", "limit": 55, "rule": "max",
     "source": "Bench test T-02"},
    {"id": "R3", "name": "Run time, one charge", "key": "runtime", "unit": "min", "limit": 120, "rule": "min",
     "source": "Bench test T-03"},
    {"id": "R4", "name": "Unit cost", "key": "cost", "unit": "USD", "limit": 38.0, "rule": "max",
     "source": "BOM roll-up"},
    {"id": "R5", "name": "Grip comfort, small hands", "key": "grip", "unit": "of 5", "limit": 4.0, "rule": "min",
     "source": "User test U-01"},
    {"id": "R6", "name": "Head stays seated", "key": "cycles", "unit": "cycles", "limit": 10000, "rule": "min",
     "source": "Bench test T-06"},
    {"id": "R7", "name": "1 m drops with no crack", "key": "drops", "unit": "of 6", "limit": 6, "rule": "min",
     "source": "Bench test T-07"},
]

BASE_MEASURED = {"noise": 58, "runtime": 142, "grip": 3.2, "cycles": 6400, "drops": 6}

CHANGES = [
    {"id": "C1", "title": "Tighter head socket with a detent spring", "part": "P-107",
     "from": "Plain push fit, 0.02 to 0.14 mm clearance", "to": "0.02 to 0.06 mm clearance and a detent spring",
     "cost": 0.35, "mass": 4, "effects": {"cycles": 12800}, "predicted": {"cycles": 12000},
     "retest": "T-06 strike cycling, 5 units", "days": 6,
     "accept": "No head movement or ejection through 10,000 cycles on 5 of 5 units"},
    {"id": "C2", "title": "Rubber motor mount", "part": "P-101", "from": "Motor screwed to the housing bosses",
     "to": "Motor seated in a 50 Shore A rubber cradle", "cost": 0.80, "mass": 12, "effects": {"noise": -5},
     "predicted": {"noise": -4}, "retest": "T-02 noise, anechoic box", "days": 4,
     "accept": "55 dBA or less at 30 cm, top speed, under 5 kg load"},
    {"id": "C3", "title": "Slimmer grip with soft overmould", "part": "P-105", "from": "38 mm grip, hard ABS",
     "to": "34 mm grip, 60 Shore A overmould", "cost": 0.90, "mass": -8, "effects": {"grip": 1.1},
     "predicted": {"grip": 0.9}, "retest": "U-02 user test, 12 people", "days": 9,
     "accept": "Small-hand comfort 4.0 or higher, no drop in large-hand comfort"},
    {"id": "C4", "title": "Smaller battery pack", "part": "P-102", "from": "4 cell 2500 mAh",
     "to": "4 cell 1850 mAh", "cost": -1.90, "mass": -85, "effects": {"runtime": -37},
     "predicted": {"runtime": -37}, "retest": "T-03 run time, 3 units", "days": 3,
     "accept": "120 min or more on one charge at middle speed"},
    {"id": "C5", "title": "Glass-filled nylon housing, thinner wall", "part": "P-104", "from": "ABS, 2.8 mm wall",
     "to": "PA6-GF15, 2.0 mm wall with ribs", "cost": 0.25, "mass": -70, "effects": {"drops": 0},
     "predicted": {"drops": 0}, "retest": "T-07 drop test, 6 units", "days": 12,
     "accept": "No crack or rattle after 1 m drops, 6 of 6 units"},
    {"id": "C6", "title": "Mould trim ring and badge plate as one part", "part": "P-108",
     "from": "Two parts, glued by hand", "to": "One moulded part, snap fit", "cost": -1.80, "mass": -6,
     "effects": {}, "predicted": {}, "retest": "Fit and gap check, 10 units", "days": 2,
     "accept": "Gap under 0.3 mm all round, no glue step on the line"},
]

# severity, occurrence, detection (1 to 10)
FAILURES = [
    {"id": "F1", "item": "Head socket", "mode": "Head works loose and flies off",
     "effect": "Can strike the user", "s": 9, "o": 6, "d": 5, "fix": "C1", "after": (9, 2, 3),
     "why": ["Head ejected at 6,400 cycles", "Socket grip fell as the wall wore",
             "Clearance at the top of tolerance left too little contact",
             "Drawing allows 0.14 mm; no detent was specified"]},
    {"id": "F2", "item": "Motor mount", "mode": "Housing buzzes under load", "effect": "Returns for noise",
     "s": 5, "o": 8, "d": 3, "fix": "C2", "after": (5, 3, 3),
     "why": ["58 dBA measured, limit 55", "Peak follows motor speed", "Motor bolted straight to the shell"]},
    {"id": "F3", "item": "Grip", "mode": "Small hands cannot close around the handle",
     "effect": "Tiredness, device dropped", "s": 6, "o": 7, "d": 3, "fix": "C3", "after": (6, 3, 3),
     "why": ["4 of 4 small-hand testers reported strain", "38 mm handle is above their comfortable grip",
             "Handle size was set around the battery, not the hand"]},
    {"id": "F4", "item": "Battery pack", "mode": "Cell overheats while charging", "effect": "Fire risk",
     "s": 10, "o": 2, "d": 3, "fix": None, "after": None,
     "why": ["Held by the protection board and thermistor already on the drawing; verified on test T-09"]},
]

# tester, hand size, comfort before, comfort after the slimmer grip, what they said
TESTERS = [
    ("U01", "Small", 3, 4, "Cannot get my fingers round it"), ("U02", "Small", 3, 5, "Wrist tired after two minutes"),
    ("U03", "Small", 4, 4, "Fine on legs, hard on shoulders"), ("U04", "Small", 3, 4, "Nearly dropped it"),
    ("U05", "Medium", 4, 4, "Comfortable"), ("U06", "Medium", 4, 5, "Bit wide"),
    ("U07", "Medium", 4, 4, "Buzz in the palm"), ("U08", "Medium", 5, 5, "Good weight"),
    ("U09", "Large", 5, 5, "Good"), ("U10", "Large", 4, 4, "Head rattled"),
    ("U11", "Large", 4, 4, "Loud"), ("U12", "Large", 5, 5, "Liked the grip"),
]
