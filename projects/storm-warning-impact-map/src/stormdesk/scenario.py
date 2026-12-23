"""Invented region and a scripted afternoon of observations. Each step is 15 minutes."""

START_MINUTES = 14 * 60
STEP_MINUTES = 15
HISTORY_STEPS = 4
LAST_STEP = 12

# (name, population, west, south, east, north)
COUNTIES = [
    ("Alder", 18400, -96.00, 38.60, -95.55, 39.00),
    ("Birch", 61200, -95.55, 38.60, -95.10, 39.00),
    ("Cutler", 9300, -95.10, 38.60, -94.65, 39.00),
    ("Dunmore", 27800, -96.00, 39.00, -95.55, 39.40),
    ("Elk Fork", 143500, -95.55, 39.00, -95.10, 39.40),
    ("Fairlie", 34100, -95.10, 39.00, -94.65, 39.40),
]

RIVER = ("Sable River", [(-95.92, 39.27), (-95.72, 39.20), (-95.52, 39.17), (-95.36, 39.09),
                         (-95.20, 39.03), (-95.02, 38.93), (-94.84, 38.86), (-94.70, 38.77)])

# (id, name, order downstream, action stage, flood stage, lon, lat)
GAUGES = [
    ("SBL1", "Sable River at Millbrook", 1, 9.0, 12.0, -95.72, 39.20),
    ("SBL2", "Sable River at Carver", 2, 14.0, 17.0, -95.36, 39.09),
    ("SBL3", "Sable River at Oxbow", 3, 16.0, 20.0, -95.02, 38.93),
    ("SBL4", "Sable River at Lowell Dam", 4, 18.0, 23.0, -94.84, 38.86),
]

SITES = [
    ("Millbrook Elementary", "school", -95.70, 39.215),
    ("Millbrook Care Home", "care home", -95.69, 39.19),
    ("Carver General Hospital", "hospital", -95.37, 39.11),
    ("Carver High School", "school", -95.33, 39.08),
    ("Eastgate Mobile Home Park", "mobile home park", -95.27, 39.07),
    ("Elk Fork Fairgrounds", "outdoor venue", -95.18, 39.14),
    ("Oxbow Primary School", "school", -95.04, 38.945),
    ("Fairlie Medical Center", "hospital", -94.90, 39.14),
    ("Lowell Campground", "outdoor venue", -94.85, 38.875),
    ("Dunmore Senior Living", "care home", -95.80, 39.30),
    ("Birch Valley School", "school", -95.30, 38.78),
]

STAGES = {
    "SBL1": [6.1, 6.4, 6.9, 7.6, 8.8, 10.4, 12.3, 13.8, 14.6, 14.9, 14.7, 14.2, 13.5],
    "SBL2": [10.2, 10.3, 10.6, 11.0, 11.7, 12.9, 14.6, 16.2, 17.5, 18.4, 18.9, 19.0, 18.7],
    "SBL3": [12.0, 12.0, 12.1, 12.3, 12.6, 13.0, 13.7, 14.8, 16.1, 17.6, 19.0, 20.1, 20.8],
    "SBL4": [14.5, 14.5, 14.5, 14.6, 14.7, 14.9, 15.2, 15.7, 16.4, 17.3, 18.2, 19.1, 19.9],
}
RAIN = {
    "SBL1": [0.0, 0.1, 0.2, 0.4, 0.9, 1.4, 1.6, 1.1, 0.6, 0.3, 0.1, 0.0, 0.0],
    "SBL2": [0.0, 0.0, 0.1, 0.2, 0.5, 1.0, 1.5, 1.7, 1.0, 0.5, 0.2, 0.1, 0.0],
    "SBL3": [0.0, 0.0, 0.0, 0.1, 0.1, 0.4, 0.8, 1.2, 1.4, 0.9, 0.5, 0.2, 0.1],
    "SBL4": [0.0, 0.0, 0.0, 0.0, 0.1, 0.2, 0.4, 0.8, 1.1, 1.2, 0.7, 0.3, 0.1],
}

# Storm cell position (lon, lat, peak gust mph) per step; it moves east-northeast.
CELLS = [(-95.99 + 0.085 * i, 38.93 + 0.022 * i, g) for i, g in
         enumerate([28, 33, 39, 45, 52, 59, 64, 67, 63, 58, 51, 44, 38])]
CELL_HEADING = 72
CELL_SPEED_MPH = 22

# Deliberately bad messages in the feed: step -> (gauge, stage, step it claims to be)
BAD_MESSAGES = {
    5: [("SBL2", 99.9, 5)],
    6: [("SBL1", 10.4, 5)],
    8: [("SBL9", 11.0, 8)],
}


def clock(step: int) -> str:
    minutes = START_MINUTES + (step - HISTORY_STEPS) * STEP_MINUTES
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def check_reading(gauge: str, stage: float, claimed: int, step: int, known: set[str], last: float | None) -> str | None:
    """Reason to reject an incoming reading, or None to accept it."""
    if gauge not in known:
        return f"unknown gauge {gauge}"
    if claimed != step:
        return f"stale message: it is for {clock(claimed)}"
    if not 0 <= stage <= 60:
        return f"stage {stage:g} ft is outside 0 to 60 ft"
    if last is not None and abs(stage - last) > 6:
        return f"jump of {abs(stage - last):.1f} ft in 15 minutes"
    return None
