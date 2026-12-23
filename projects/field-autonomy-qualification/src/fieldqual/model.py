"""Invented sensor figures and field log for one feature: stop for a person in the path, no operator in the cab."""

from dataclasses import dataclass

MPH = 0.44704
DECEL = 1.2
CLEARANCE_M = 1.5
FRAME_S = 0.1
ACTUATION_S = 0.8
IMPLEMENT_FT = 40
FIELD_EFFICIENCY = 0.82
MIN_MARGIN_M = 1.0
MAX_FALSE_PER_100 = 1.0
MIN_ACRES_HOUR = 30.0
MIN_HOURS = 40

CONDITIONS = {
    "clear": "Clear daylight",
    "dust": "Heavy dust",
    "residue": "Tall crop residue",
    "low_sun": "Low sun",
    "night": "Night",
}

SENSORS = {
    "camera": "Stereo cameras",
    "camera_radar": "Stereo cameras + radar",
    "camera_radar_thermal": "Stereo cameras + radar + thermal",
}

# metres at which a person is detected in 95 of 100 approaches
RANGE_M = {
    "camera": {"clear": 24, "dust": 9, "residue": 15, "low_sun": 12, "night": 13},
    "camera_radar": {"clear": 26, "dust": 17, "residue": 17, "low_sun": 19, "night": 18},
    "camera_radar_thermal": {"clear": 28, "dust": 19, "residue": 21, "low_sun": 22, "night": 27},
}

# false stops per 100 acres when a single frame is enough to stop
FALSE_RAW = {
    "camera": {"clear": 1.6, "dust": 7.5, "residue": 5.2, "low_sun": 4.8, "night": 3.1},
    "camera_radar": {"clear": 1.1, "dust": 3.0, "residue": 4.1, "low_sun": 2.2, "night": 1.9},
    "camera_radar_thermal": {"clear": 0.9, "dust": 2.4, "residue": 3.4, "low_sun": 1.7, "night": 1.2},
}
FALSE_KEEP_PER_FRAME = 0.72

ADDED_COST = {"camera": 0, "camera_radar": 1800, "camera_radar_thermal": 5200}

FIELD_HOURS = {"clear": 212, "dust": 64, "residue": 91, "low_sun": 47, "night": 18}


@dataclass(frozen=True)
class Design:
    sensors: str = "camera_radar"
    speed_mph: float = 8.0
    frames: int = 3


def stop_distance(speed_mph: float, frames: int) -> float:
    v = speed_mph * MPH
    return v * (frames * FRAME_S + ACTUATION_S) + v * v / (2 * DECEL) + CLEARANCE_M


def margin(design: Design, condition: str) -> float:
    return RANGE_M[design.sensors][condition] - stop_distance(design.speed_mph, design.frames)


def false_stops(design: Design, condition: str) -> float:
    return FALSE_RAW[design.sensors][condition] * FALSE_KEEP_PER_FRAME ** (design.frames - 1)


def acres_per_hour(speed_mph: float) -> float:
    return speed_mph * IMPLEMENT_FT / 8.25 * FIELD_EFFICIENCY
