"""Scores the offline reader on hand-labelled notes, per field, misses included."""
from __future__ import annotations

from . import facts

# None means the note does not state the fact, so the right answer is to leave it blank.
CASES = [
    ("1,800 sq ft ranch in San Jose built in 1975. 200 amp panel. Ducts are in good shape.", {"city": "San Jose", "sqft": 1800, "year_built": 1975, "panel_amps": 200, "ducts": "good"}),
    ("Livermore, 2400 square feet. Torn duct in the attic. 150A service.", {"city": "Livermore", "sqft": 2400, "panel_amps": 150, "ducts": "leaky", "year_built": None}),
    ("San Francisco flat, 1100 sf, ductless, single-pane windows, 100-amp panel.", {"city": "San Francisco", "sqft": 1100, "ducts": "none", "insulation": "poor", "panel_amps": 100}),
    ("Oakland craftsman from 1924. No ducts. No heat system today.", {"city": "Oakland", "year_built": 1924, "ducts": "none", "heat_now": "nothing", "sqft": None, "panel_amps": None}),
    ("They redid everything: new attic insulation, sealed ducts, 200 amps. About 1,650 sq ft.", {"insulation": "good", "ducts": "good", "panel_amps": 200, "sqft": 1650}),
    ("Owner thinks the breaker box is a hundred amps. House is roughly fifteen hundred feet.", {"panel_amps": 100, "sqft": 1500}),
    ("The duct runs are held together with tape and half of it fell off. Baseboard heating upstairs.", {"ducts": "leaky", "heat_now": "electric resistance"}),
    ("Asked about a 200 sq ft addition next year. Gas furnace in the hall closet.", {"heat_now": "gas", "sqft": None}),
    ("Built 2005 in Redwood City, 2,050 sq ft, insulation is average, gas heat, ducts good.", {"year_built": 2005, "city": "Redwood City", "sqft": 2050, "insulation": "average", "heat_now": "gas", "ducts": "good"}),
    ("No panel photo yet. Drafty house, wall heaters run on propane.", {"panel_amps": None, "insulation": "poor", "heat_now": "gas"}),
]


def run() -> dict:
    per = {k: {"field": f["label"], "right": 0, "wrong": 0, "missed": 0, "total": 0} for k, f in facts.FIELDS.items()}
    for notes, truth in CASES:
        got = facts.read_offline(notes)
        for key, want in truth.items():
            have = got.get(key, {}).get("value")
            per[key]["total"] += 1
            if have == want:
                per[key]["right"] += 1
            elif have is None:
                per[key]["missed"] += 1
            else:
                per[key]["wrong"] += 1
    rows = list(per.values())
    return {"reader": "offline rules", "notes": len(CASES), "rows": rows, "wrong": sum(r["wrong"] for r in rows)}


if __name__ == "__main__":
    report = run()
    for r in report["rows"]:
        print(f"{r['field']:<26} right {r['right']}/{r['total']}  missed {r['missed']}  wrong {r['wrong']}")
