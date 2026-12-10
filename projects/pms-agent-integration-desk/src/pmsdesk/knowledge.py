"""Customer policy notes contradict each other. Pick one by rule and show what was ignored."""

NOTES = [
    {"id": "KB-1", "scope": "portfolio", "property": None, "updated": "2026-11-02",
     "late_fee": 25, "text": "Late checkout costs $25 at all homes."},
    {"id": "KB-2", "scope": "property", "property": "Seaside Loft 3", "updated": "2025-06-18",
     "late_fee": 20, "text": "Seaside Loft 3: late checkout is $20."},
    {"id": "KB-3", "scope": "property", "property": "Seaside Loft 3", "updated": "2026-10-09",
     "late_fee": 35, "text": "Seaside Loft 3: late checkout is now $35 because of the new cleaner schedule."},
    {"id": "KB-4", "scope": "property", "property": "Cedar Cabin", "updated": "2026-08-30",
     "late_fee": 30, "text": "Cedar Cabin: late checkout is $30."},
]


def late_fee(prop: str) -> tuple[dict, list]:
    relevant = [n for n in NOTES if n["property"] in (None, prop)]
    ranked = sorted(relevant, key=lambda n: (n["scope"] == "property", n["updated"]), reverse=True)
    chosen = ranked[0]
    ignored = [
        {"id": n["id"], "text": n["text"],
         "why": "portfolio default, a note for this property wins" if n["scope"] != chosen["scope"]
         else f'older than {chosen["id"]} ({n["updated"]})'}
        for n in ranked[1:]
    ]
    return chosen, ignored
