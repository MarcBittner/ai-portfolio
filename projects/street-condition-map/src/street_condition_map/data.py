"""Seeded synthetic city: fictional districts, landmarks, streets, and three survey passes of detections."""

import random
from dataclasses import dataclass

from street_condition_map import geo

PASSES = ["2026-03", "2026-06", "2026-09"]
CATEGORIES = {
    "illegal_dumping": "Illegal dumping",
    "overgrown_lot": "Overgrown lot",
    "abandoned_vehicle": "Abandoned vehicle",
    "pothole": "Pothole",
    "graffiti": "Graffiti",
    "blighted_structure": "Blighted structure",
}
DISTRICTS = {
    "Riverside": (1000, 600, 650),
    "Old Mill": (850, 1900, 600),
    "Eastgate": (3000, 700, 650),
    "Hilltop": (3100, 2200, 600),
    "Market Square": (2000, 1500, 500),
    "Harbor Flats": (1900, 2600, 550),
}
LANDMARKS = {
    "school": ("Lincoln Elementary", 2150, 1650),
    "park": ("Founders Park", 900, 1500),
    "hospital": ("St. Anne Hospital", 3050, 1500),
    "rail yard": ("Central Rail Yard", 1900, 400),
}
# (category, district) -> share of that category's detections placed around the district centre
HOTSPOTS = {
    "illegal_dumping": ["Old Mill", "Eastgate", "Market Square"],
    "overgrown_lot": ["Eastgate", "Hilltop", "Harbor Flats"],
    "abandoned_vehicle": ["Riverside", "Harbor Flats"],
    "pothole": ["Market Square", "Old Mill", "Hilltop"],
    "graffiti": ["Market Square", "Riverside"],
    "blighted_structure": ["Old Mill", "Eastgate"],
}
COUNTS = {"illegal_dumping": 210, "overgrown_lot": 190, "abandoned_vehicle": 120,
          "pothole": 170, "graffiti": 150, "blighted_structure": 90}


@dataclass(frozen=True)
class Detection:
    id: int
    category: str
    x: float
    y: float
    district: str
    confidence: float
    severity: int
    first_pass: int
    last_pass: int  # index of the last survey pass it was seen in

    @property
    def status(self) -> str:
        if self.last_pass < len(PASSES) - 1:
            return "resolved"
        return "new" if self.first_pass == len(PASSES) - 1 else "open"

    @property
    def latlon(self) -> tuple[float, float]:
        return geo.to_latlon(self.x, self.y)


def district_of(x: float, y: float) -> str:
    return min(DISTRICTS, key=lambda d: geo.dist((x, y), DISTRICTS[d][:2]) / DISTRICTS[d][2])


def _clamp(v: float, hi: float) -> float:
    return max(20.0, min(hi - 20.0, v))


def build(seed: int = 7) -> list[Detection]:
    rng = random.Random(seed)
    out: list[Detection] = []
    for cat, n in COUNTS.items():
        hot = HOTSPOTS[cat]
        for _ in range(n):
            if rng.random() < 0.72:
                cx, cy, spread = DISTRICTS[rng.choice(hot)]
                x, y = rng.gauss(cx, spread * 0.55), rng.gauss(cy, spread * 0.55)
            else:
                x, y = rng.uniform(0, geo.WIDTH_M), rng.uniform(0, geo.HEIGHT_M)
            x, y = _clamp(x, geo.WIDTH_M), _clamp(y, geo.HEIGHT_M)
            first = rng.choices([0, 1, 2], weights=[5, 3, 3])[0]
            resolved = first < 2 and rng.random() < (0.55 if cat in ("pothole", "graffiti") else 0.3)
            last = rng.randint(first, 1) if resolved else 2
            out.append(Detection(
                id=0, category=cat, x=round(x, 1), y=round(y, 1), district=district_of(x, y),
                confidence=round(min(0.99, max(0.35, rng.gauss(0.82, 0.12))), 2),
                severity=rng.choices([1, 2, 3], weights=[4, 4, 2])[0], first_pass=first, last_pass=last))
    out.sort(key=lambda d: (d.x, d.y))
    return [Detection(**{**d.__dict__, "id": i + 1}) for i, d in enumerate(out)]


DETECTIONS = build()
BY_ID = {d.id: d for d in DETECTIONS}


def streets() -> list[list[tuple[float, float]]]:
    """A fictional street grid with a diagonal avenue, for the base map only."""
    lines = [[(x, 0.0), (x, geo.HEIGHT_M)] for x in range(250, 4000, 500)]
    lines += [[(0.0, y), (geo.WIDTH_M, y)] for y in range(250, 3000, 500)]
    lines.append([(0.0, 300.0), (geo.WIDTH_M, 2700.0)])
    return [[(float(a), float(b)) for a, b in line] for line in lines]
