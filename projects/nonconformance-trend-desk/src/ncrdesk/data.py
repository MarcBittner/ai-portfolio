"""Invented nonconformance records, PLM part revisions and weekly build counts. Seeded, so every start is identical."""

import random
from datetime import date, timedelta

START = date(2025, 1, 6)
WEEKS = 52

PARTS = [
    ("BRK-2041", "Actuator support bracket", ("A", "B", "C")),
    ("HSG-7710", "Valve housing casting", ("A", "B")),
    ("PNL-3302", "Access panel assembly", ("B", "C")),
    ("HRN-5120", "Sensor wire harness", ("A", "B")),
    ("FTG-0988", "Hydraulic fitting", ("D",)),
]

# (family, part, station, supplier, wording pieces, cause, corrective action)
FAMILIES = {
    "hole": (
        "BRK-2041", "Drill cell 2", "In-house",
        (["Fastener hole", "Attach hole", "Drilled hole"], ["diameter oversize", "measured over maximum diameter",
         "oversize and out of round"], ["at lug flange", "on mounting flange", "in the lug pattern"]),
        "Drill fixture bushing worn past its wear limit.",
        "Replaced fixture bushing, added bushing wear check every 200 parts, updated work instruction.",
    ),
    "porosity": (
        "HSG-7710", "Receiving inspection", "Northgate Castings",
        (["Porosity", "Gas porosity voids", "Subsurface porosity"], ["found in casting wall", "exposed after machining",
         "seen on X-ray of casting"], ["near port boss", "at the inlet port", "around the sealing face"]),
        "Supplier melt degassing step skipped on second shift.",
        "Supplier added degas log sign-off; X-ray sampling raised until three clean lots.",
    ),
    "sealant": (
        "PNL-3302", "Seal bay 4", "In-house",
        (["Sealant", "Faying surface sealant", "Fillet seal"], ["not cured, tacky to touch", "soft after cure time",
         "failed hardness check"], ["along panel edge", "at fastener row", "on inner seam"]),
        "Bay humidity below the sealant cure range.",
        "Added humidity logging with a hold point before close-out.",
    ),
    "crimp": (
        "HRN-5120", "Harness bench 1", "In-house",
        (["Crimp", "Contact crimp", "Pin crimp"], ["failed pull test", "pulled out below minimum force",
         "height out of tolerance"], ["on connector P1", "at sensor connector", "on the ground lead"]),
        "Crimp tool past calibration interval.",
        "Recalibrated tools and blocked issue of overdue tools at the crib.",
    ),
    "scratch": (
        "FTG-0988", "Kitting", "Harbor Fluid Parts",
        (["Scratch", "Handling scratch", "Nick"], ["on sealing surface", "across flare seat", "on threads"],
         ["noted at unpack", "found during kitting", "after transport"]),
        "Fittings packed loose in shared bags.",
        "Supplier moved to capped, individually bagged fittings.",
    ),
}

BASE_RATE = {"hole": 0.7, "porosity": 1.0, "sealant": 0.8, "crimp": 0.9, "scratch": 1.1}


def parts():
    return [{"part_number": p, "revision": r, "name": n} for p, n, revs in PARTS for r in revs]


def build():
    """Returns (records, weekly_builds)."""
    rng = random.Random(7)
    revisions = {p: revs for p, _, revs in PARTS}
    records, builds = [], []
    n = 1000
    for week in range(WEEKS):
        monday = START + timedelta(weeks=week)
        builds.append({"week": monday.isoformat(), "units": rng.randint(90, 110)})
        for family, (part, station, supplier, words, cause, action) in FAMILIES.items():
            rate = BASE_RATE[family]
            if family == "hole" and week >= 34:
                rate = 6.5
            if family == "porosity" and 18 <= week < 24:
                rate = 3.0
            count = int(rate) + (rng.random() < rate - int(rate))
            count = max(0, count + rng.choice((-1, 0, 0, 0, 1)))
            for _ in range(count):
                n += 1
                closed = week < 44 and rng.random() < 0.8
                rev = rng.choice(revisions[part])
                if family == "hole" and week >= 34:
                    rev = "C" if rng.random() < 0.9 else "B"
                text = " ".join(rng.choice(group) for group in words) + "."
                records.append({
                    "ncr_id": f"NCR-{n}", "opened": (monday + timedelta(days=rng.randint(0, 4))).isoformat(),
                    "part_number": part, "revision": rev, "station": station, "supplier": supplier,
                    "description": text, "status": "Closed" if closed else "Open",
                    "root_cause": cause if closed else "", "corrective_action": action if closed else "",
                })
    bad = [dict(records[40], ncr_id="NCR-9001", revision="F"),
           dict(records[75], ncr_id="NCR-9002", part_number="BRK-2O41"),
           dict(records[120]),
           dict(records[200], ncr_id="NCR-9003", description="")]
    return records + bad, builds
