from __future__ import annotations

PLATFORM = {
    "aluminum-casting": {"force_n": 40, "feed_mm_s": 120, "passes": 3, "grit": 180},
    "carbon-composite": {"force_n": 25, "feed_mm_s": 150, "passes": 4, "grit": 240},
    "steel-weld": {"force_n": 60, "feed_mm_s": 90, "passes": 5, "grit": 120},
}

ACCEPTANCE = {
    "aluminum-casting": {"ra_max_um": 1.6, "min_parts": 5},
    "carbon-composite": {"ra_max_um": 0.8, "min_parts": 5},
    "steel-weld": {"ra_max_um": 3.2, "min_parts": 5},
}

SITES = {
    "harbor-fab": "Harbor Fab (invented): marine aluminum housings",
    "delta-composites": "Delta Composites (invented): carbon fairings",
    "ridge-castings": "Ridge Castings (invented): aluminum pump bodies",
    "summit-weld": "Summit Weld (invented): steel frames",
}

NOTES = [
    {"id": "n1", "site": "harbor-fab", "who": "operator, night shift",
     "text": "Parts come off the cell with swirl marks and the QC gauge reads rough, about 2.4 Ra on housings, maybe 30 percent get reworked by hand."},
    {"id": "n2", "site": "delta-composites", "who": "line lead",
     "text": "The pad goes through the top ply on fairing edges. Scrap is 4 parts a week since we started the new layup."},
    {"id": "n3", "site": "ridge-castings", "who": "manufacturing engineer",
     "text": "Pump bodies come out rough, Ra is 2.1 on the gauge and rework takes 6 hours a week."},
    {"id": "n4", "site": "summit-weld", "who": "supervisor",
     "text": "The cell is too slow. Cycle is 11 minutes a frame and the welders are waiting on it."},
    {"id": "n5", "site": "harbor-fab", "who": "operator, day shift",
     "text": "Nobody on days knows how to restart the cell after a fault, we call the night guy at home."},
    {"id": "n6", "site": "summit-weld", "who": "maintenance",
     "text": "Something is off with the force sensor, it drifts and the readings jump around."},
    {"id": "n7", "site": "ridge-castings", "who": "plant manager",
     "text": "Can the robot make the whole plant run better?"},
]

RUNS = [
    {"id": "r1", "site": "harbor-fab", "material": "aluminum-casting", "label": "baseline platform recipe",
     "recipe": {"force_n": 40, "feed_mm_s": 120, "passes": 3, "grit": 180}, "ra": [2.5, 2.3, 2.6, 2.4, 2.2, 2.5]},
    {"id": "r2", "site": "harbor-fab", "material": "aluminum-casting", "label": "finer grit, lower force",
     "recipe": {"force_n": 32, "feed_mm_s": 120, "passes": 3, "grit": 240}, "ra": [1.3, 1.4, 1.2, 1.5, 1.3, 1.4]},
    {"id": "r3", "site": "ridge-castings", "material": "aluminum-casting", "label": "finer grit, lower force",
     "recipe": {"force_n": 34, "feed_mm_s": 120, "passes": 3, "grit": 240}, "ra": [1.4, 1.5, 1.3, 1.6, 1.4]},
    {"id": "r4", "site": "delta-composites", "material": "carbon-composite", "label": "lower force on edges",
     "recipe": {"force_n": 18, "feed_mm_s": 150, "passes": 5, "grit": 240}, "ra": [0.6, 0.7, 0.6, 0.5, 0.7, 0.6]},
    {"id": "r5", "site": "summit-weld", "material": "steel-weld", "label": "faster feed",
     "recipe": {"force_n": 60, "feed_mm_s": 140, "passes": 5, "grit": 120}, "ra": [3.0, 3.6, 3.4, 3.1, 3.5]},
    {"id": "r6", "site": "ridge-castings", "material": "aluminum-casting", "label": "short trial, 3 parts",
     "recipe": {"force_n": 20, "feed_mm_s": 120, "passes": 3, "grit": 240}, "ra": [1.1, 1.2, 1.1]},
]
