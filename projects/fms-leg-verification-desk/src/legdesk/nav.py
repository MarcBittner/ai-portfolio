"""Leg geometry and waypoint sequencing on a spherical earth. Invented software, not for navigation."""

from math import asin, atan2, cos, degrees, radians, sin, sqrt, tan

EARTH_NM = 3440.065
G = 9.80665
BANK_LIMIT_DEG = 25.0
MAX_POSITION_AGE_S = 1.0
BUILDS = {"1.4": "Build 1.4 (released)", "1.5": "Build 1.5 (candidate)"}


def distance_nm(a, b) -> float:
    la1, lo1, la2, lo2 = map(radians, (*a, *b))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * EARTH_NM * asin(sqrt(h))


def course_deg(a, b) -> float:
    la1, lo1, la2, lo2 = map(radians, (*a, *b))
    y = sin(lo2 - lo1) * cos(la2)
    x = cos(la1) * sin(la2) - sin(la1) * cos(la2) * cos(lo2 - lo1)
    return degrees(atan2(y, x)) % 360


def turn_angle_deg(inbound: float, outbound: float, build: str = "1.4") -> float:
    if build == "1.5":
        return outbound - inbound  # seeded fault: no wrap across north
    return (outbound - inbound + 540) % 360 - 180


def turn_radius_nm(ground_speed_kt: float, bank_deg: float) -> float:
    v = ground_speed_kt * 1852 / 3600
    return v * v / (G * tan(radians(min(bank_deg, BANK_LIMIT_DEG)))) / 1852


def anticipation_nm(radius_nm: float, turn_deg: float) -> float:
    return radius_nm * tan(radians(min(abs(turn_deg), 135.0)) / 2)


def sequence_decision(valid: bool, abeam: bool, fly_by: bool, in_turn: bool) -> bool:
    return valid and (abeam or (fly_by and in_turn))


def plan(waypoints: list[dict], ground_speed_kt: float, bank_deg: float, build: str = "1.4") -> dict:
    pts = [(w["lat"], w["lon"]) for w in waypoints]
    radius = turn_radius_nm(ground_speed_kt, bank_deg)
    legs = []
    for i in range(len(pts) - 1):
        leg = {
            "from": waypoints[i]["name"],
            "to": waypoints[i + 1]["name"],
            "distance_nm": round(distance_nm(pts[i], pts[i + 1]), 2),
            "course_deg": round(course_deg(pts[i], pts[i + 1]), 1) % 360,
            "turn_deg": None,
            "start_turn_nm": None,
            "warning": None,
        }
        if i + 2 < len(pts):
            fly_by = waypoints[i + 1].get("type", "fly-by") == "fly-by"
            turn = turn_angle_deg(course_deg(pts[i], pts[i + 1]), course_deg(pts[i + 1], pts[i + 2]), build)
            leg["turn_deg"] = round(turn, 1)
            leg["start_turn_nm"] = round(anticipation_nm(radius, turn), 2) if fly_by else 0.0
            if leg["start_turn_nm"] > 0.4 * leg["distance_nm"]:
                leg["warning"] = "Turn starts more than 40 % back along the leg"
        legs.append(leg)
    return {"radius_nm": round(radius, 3), "bank_used_deg": min(bank_deg, BANK_LIMIT_DEG), "legs": legs}
