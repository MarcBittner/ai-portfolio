"""Invented patients. Each week holds the photo parameters, what the patient reported and drop use."""
from __future__ import annotations

from .images import Shot


def _week(week, seed, redness, spot=0.0, light=1.0, warmth=0.0, blur=0, pain=1, adherence=0.95,
          vision_worse=False, light_sensitive=False):
    return {
        "week": week,
        "shot": Shot(redness=redness, spot=spot, light=light, warmth=warmth, blur=blur, seed=seed),
        "pain": pain,
        "vision_worse": vision_worse,
        "light_sensitive": light_sensitive,
        "adherence": adherence,
    }


PATIENTS = [
    {
        "id": "p1",
        "name": "Patient A",
        "summary": "Contact lens wearer, treated for an irritated right eye",
        "contact_lens": True,
        "treatment": "antibiotic drops, four times a day",
        "weeks": [
            _week(0, 11, 0.45, pain=4),
            _week(1, 12, 0.34, pain=3),
            _week(2, 13, 0.26, pain=2),
            _week(3, 14, 0.52, spot=0.55, pain=6, adherence=0.4, light_sensitive=True),
        ],
    },
    {
        "id": "p2",
        "name": "Patient B",
        "summary": "Dry eye, nightly lubricant",
        "contact_lens": False,
        "treatment": "lubricating drops at night",
        "weeks": [
            _week(0, 21, 0.30, pain=2),
            _week(2, 22, 0.24, pain=1),
            _week(4, 23, 0.20, pain=1),
            _week(6, 24, 0.20, warmth=1.0, pain=1),
        ],
    },
    {
        "id": "p3",
        "name": "Patient C",
        "summary": "Seasonal allergy, drops stopped early",
        "contact_lens": False,
        "treatment": "antihistamine drops, twice a day",
        "weeks": [
            _week(0, 31, 0.28),
            _week(1, 32, 0.22),
            _week(2, 33, 0.36, adherence=0.5, pain=2),
            _week(3, 34, 0.55, adherence=0.2, pain=3),
        ],
    },
    {
        "id": "p4",
        "name": "Patient D",
        "summary": "Follow-up after a scratched cornea",
        "contact_lens": False,
        "treatment": "antibiotic ointment, twice a day",
        "weeks": [
            _week(0, 41, 0.40, spot=0.4, pain=5),
            _week(1, 42, 0.30, spot=0.25, pain=3),
            _week(2, 43, 0.22, pain=1),
            _week(3, 44, 0.22, light=0.45, pain=1),
        ],
    },
]
BY_ID = {p["id"]: p for p in PATIENTS}

PRESETS = {
    "healing": {"label": "Eye is healing", "redness": 0.15, "spot": 0.0, "light": 1.0, "warmth": 0.0, "blur": 0},
    "lamp": {"label": "Same eye, warm lamp", "redness": 0.2, "spot": 0.0, "light": 1.0, "warmth": 1.0, "blur": 0},
    "spot": {"label": "New white spot", "redness": 0.5, "spot": 0.65, "light": 1.0, "warmth": 0.0, "blur": 0},
    "dark": {"label": "Too dark to read", "redness": 0.2, "spot": 0.0, "light": 0.45, "warmth": 0.0, "blur": 0},
    "blurry": {"label": "Blurry photo", "redness": 0.3, "spot": 0.0, "light": 1.0, "warmth": 0.0, "blur": 5},
}
