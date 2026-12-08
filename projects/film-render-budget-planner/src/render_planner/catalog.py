"""Synthetic generation-model catalog. Prices, speeds and failure rates are invented for the demo."""

NEEDS = ["faces", "motion", "landscape", "text", "stylized"]
TIERS = {"draft": {"q": 0.7, "cost": 0.45, "speed": 0.4}, "final": {"q": 1.0, "cost": 1.0, "speed": 1.0}}

PROVIDERS = {
    "motion-pro": {
        "label": "Motion Pro", "cps": 3.60, "render_x": 14.0, "fail": 0.10, "slots": 2, "max_clip": 8,
        "quality": {"faces": 0.62, "motion": 0.95, "landscape": 0.80, "text": 0.35, "stylized": 0.60},
    },
    "face-studio": {
        "label": "Face Studio", "cps": 2.70, "render_x": 10.0, "fail": 0.05, "slots": 2, "max_clip": 10,
        "quality": {"faces": 0.94, "motion": 0.60, "landscape": 0.70, "text": 0.50, "stylized": 0.55},
    },
    "wide-scenic": {
        "label": "Wide Scenic", "cps": 1.65, "render_x": 8.0, "fail": 0.04, "slots": 3, "max_clip": 10,
        "quality": {"faces": 0.40, "motion": 0.58, "landscape": 0.93, "text": 0.30, "stylized": 0.72},
    },
    "type-clean": {
        "label": "Type Clean", "cps": 1.20, "render_x": 5.0, "fail": 0.03, "slots": 2, "max_clip": 6,
        "quality": {"faces": 0.35, "motion": 0.40, "landscape": 0.55, "text": 0.96, "stylized": 0.85},
    },
    "budget-fast": {
        "label": "Budget Fast", "cps": 0.60, "render_x": 3.0, "fail": 0.18, "slots": 4, "max_clip": 5,
        "quality": {"faces": 0.50, "motion": 0.52, "landscape": 0.60, "text": 0.45, "stylized": 0.58},
    },
}


def options(secs: int, need: str, down: frozenset = frozenset()) -> list[dict]:
    """Every provider/tier that can render this shot, with expected cost counting retries."""
    out = []
    for pid, p in PROVIDERS.items():
        if pid in down or secs > p["max_clip"]:
            continue
        for tid, t in TIERS.items():
            out.append(
                {
                    "provider": pid,
                    "tier": tid,
                    "quality": round(p["quality"][need] * t["q"], 4),
                    "cost": secs * p["cps"] * t["cost"] / (1 - p["fail"]),
                    "render_s": secs * p["render_x"] * t["speed"] / (1 - p["fail"]),
                }
            )
    return out
