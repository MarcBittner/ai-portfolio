CATEGORIES = ("normal", "action", "minor", "moderate", "major")


def flood_category(stage_ft: float, thresholds: dict[str, float]) -> str:
    found = "normal"
    for name in CATEGORIES[1:]:
        if stage_ft >= thresholds[name]:
            found = name
    return found


def rise_per_hour(readings: list[float]) -> float:
    if len(readings) < 2:
        return 0.0
    return round((readings[-1] - readings[0]) / (len(readings) - 1), 3)


def worst(categories: list[str]) -> str:
    return max(categories, key=CATEGORIES.index, default="normal")
