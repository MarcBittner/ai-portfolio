"""Made-up evaluation results. Every number here is invented and fixed, so a run repeats exactly."""

SITES = {"harbor": "Harbor campus loop", "midtown": "Midtown streets", "station": "Station route (drives on the left)"}
CONDITIONS = {"day": "day", "night": "night", "rain": "rain"}
OBJECTS = {"vehicle": "vehicles", "pedestrian": "pedestrians", "cyclist": "cyclists"}
CRITICAL = ("pedestrian", "cyclist")

EVENTS = {"vehicle": 40000, "pedestrian": 16000, "cyclist": 8000}
CONDITION_SHARE = {"day": 1.0, "night": 0.3, "rain": 0.2}
SITE_SHARE = {
    "harbor": {"vehicle": 0.6, "pedestrian": 1.5, "cyclist": 0.8},
    "midtown": {"vehicle": 1.2, "pedestrian": 1.0, "cyclist": 1.0},
    "station": {"vehicle": 0.8, "pedestrian": 0.8, "cyclist": 0.35},
}

SHIPPED_RECALL = {"vehicle": 0.985, "pedestrian": 0.955, "cyclist": 0.925}
SHIPPED_PENALTY = {
    "day": {"vehicle": 0.0, "pedestrian": 0.0, "cyclist": 0.0},
    "night": {"vehicle": -0.02, "pedestrian": -0.05, "cyclist": -0.06},
    "rain": {"vehicle": -0.015, "pedestrian": -0.03, "cyclist": -0.04},
}

CANDIDATES = {
    "night": {
        "name": "A. Retrained with more night and rain data",
        "latency_ms": 46,
        "gain": {
            "day": {"vehicle": -0.002, "pedestrian": 0.002, "cyclist": 0.004},
            "night": {"vehicle": 0.008, "pedestrian": 0.03, "cyclist": 0.035},
            "rain": {"vehicle": 0.006, "pedestrian": 0.015, "cyclist": 0.02},
        },
        "site_gain": {},
        "phantom": {"harbor": 7, "midtown": 19, "station": 9},
    },
    "large": {
        "name": "B. Larger network",
        "latency_ms": 78,
        "gain": {
            "day": {"vehicle": 0.005, "pedestrian": 0.012, "cyclist": 0.02},
            "night": {"vehicle": 0.012, "pedestrian": 0.028, "cyclist": 0.034},
            "rain": {"vehicle": 0.01, "pedestrian": 0.02, "cyclist": 0.028},
        },
        "site_gain": {},
        "phantom": {"harbor": 6, "midtown": 17, "station": 8},
    },
    "relabel": {
        "name": "C. Trained on the new cyclist labeling rules",
        "latency_ms": 47,
        "gain": {
            "day": {"vehicle": 0.001, "pedestrian": 0.008, "cyclist": 0.015},
            "night": {"vehicle": 0.002, "pedestrian": 0.012, "cyclist": 0.02},
            "rain": {"vehicle": 0.001, "pedestrian": 0.01, "cyclist": 0.018},
        },
        "site_gain": {"station": {"cyclist": -0.07}},
        "phantom": {"harbor": 8, "midtown": 34, "station": 10},
    },
}

SHIPPED_PHANTOM = {"harbor": 8, "midtown": 18, "station": 9}
KILOMETERS = {"harbor": 2400, "midtown": 5100, "station": 1900}

COMPUTERS = {"newer": {"name": "Newer vehicle computer", "factor": 1.0}, "older": {"name": "Older vehicle computer", "factor": 1.7}}
PRECISIONS = {
    "fp32": {"name": "32-bit float", "speed": 1.0, "loss": {}},
    "fp16": {"name": "16-bit float", "speed": 0.68, "loss": {}},
    "int8": {
        "name": "8-bit integer",
        "speed": 0.47,
        "loss": {
            "day": {"pedestrian": -0.004, "cyclist": -0.006},
            "night": {"vehicle": -0.006, "pedestrian": -0.05, "cyclist": -0.065},
            "rain": {"vehicle": -0.004, "pedestrian": -0.02, "cyclist": -0.025},
        },
    },
}


def slices(candidate: str, precision: str) -> list[dict]:
    """One row per site, condition and object. The precision applies to the candidate; the shipped model is as it runs today."""
    model, loss = CANDIDATES[candidate], PRECISIONS[precision]["loss"]
    rows = []
    for site in SITES:
        for condition in CONDITIONS:
            for obj in OBJECTS:
                n = round(EVENTS[obj] * CONDITION_SHARE[condition] * SITE_SHARE[site][obj])
                base = SHIPPED_RECALL[obj] + SHIPPED_PENALTY[condition][obj]
                gain = model["gain"][condition][obj] + model["site_gain"].get(site, {}).get(obj, 0.0)
                rows.append(
                    {
                        "site": site,
                        "condition": condition,
                        "object": obj,
                        "slice": f"{SITES[site]}, {condition}, {OBJECTS[obj]}",
                        "events": n,
                        "shipped_found": round(n * base),
                        "candidate_found": round(n * min(base + gain + loss.get(condition, {}).get(obj, 0.0), 0.999)),
                        "critical": obj in CRITICAL,
                    }
                )
    return rows
