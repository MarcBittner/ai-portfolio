"""Screening rules for care staff. Invented thresholds for a demo, not clinical guidance."""

CONSTIPATION_MINUTES = 72 * 60
SIGNALS = {
    "gi_bleeding": "Possible GI bleeding",
    "dehydration": "Possible dehydration",
    "uti_risk": "UTI risk",
    "constipation": "Possible constipation",
}


def from_scans(recent: list[dict]) -> list[tuple[str, str]]:
    """`recent` is one resident's scans from the last 24 hours, newest last."""
    latest = recent[-1]
    found = []
    if latest["blood_index"] >= 0.6:
        found.append(("gi_bleeding", f"blood index {latest['blood_index']} in one scan"))
    concentrated = [s for s in recent if s["specific_gravity"] >= 1.028]
    if len(concentrated) >= 3:
        found.append(("dehydration", f"{len(concentrated)} concentrated samples in 24 h"))
    cloudy = [s for s in recent if s["turbidity"] >= 0.7]
    if len(cloudy) >= 2:
        found.append(("uti_risk", f"{len(cloudy)} cloudy samples in 24 h"))
    return found
