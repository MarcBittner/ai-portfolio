"""Made-up assets and captures. No real place, owner or company."""

from datetime import timedelta

from .engine import AS_OF, seal


def rec(asset, fact, value, method, days_ago, distance_m=4):
    r = {"asset": asset, "fact": fact, "value": float(value), "method": method,
         "captured": (AS_OF - timedelta(days=days_ago)).isoformat(), "distance_m": float(distance_m)}
    return {**r, "seal": seal(r)}


ASSETS = {
    "pole": [
        {"id": "P-104", "name": "Ridge Road pole 104", "at_stake": 180000},
        {"id": "P-117", "name": "Ridge Road pole 117", "at_stake": 240000},
        {"id": "P-122", "name": "Creek Spur pole 122", "at_stake": 90000},
        {"id": "P-130", "name": "Creek Spur pole 130", "at_stake": 310000},
    ],
    "bridge": [
        {"id": "B-02", "name": "Mill River crossing", "at_stake": 4200000},
        {"id": "B-07", "name": "North Fork overpass", "at_stake": 2600000},
        {"id": "B-11", "name": "Quarry Lane bridge", "at_stake": 900000},
    ],
    "fiber": [
        {"id": "F-A1", "name": "Segment A1, county road", "at_stake": 118000},
        {"id": "F-A2", "name": "Segment A2, school spur", "at_stake": 64000},
        {"id": "F-B4", "name": "Segment B4, valley run", "at_stake": 205000},
    ],
}

RECORDS = {
    "pole": [
        rec("P-104", "shell_mm", 68, "instrument", 90), rec("P-104", "clearance_m", 2.1, "lidar", 40),
        rec("P-104", "lean_deg", 2.0, "lidar", 40),
        rec("P-117", "shell_mm", 61, "instrument", 610), rec("P-117", "clearance_m", 1.8, "desk", 30),
        rec("P-117", "lean_deg", 3.1, "lidar", 75),
        rec("P-122", "shell_mm", 34, "instrument", 55), rec("P-122", "clearance_m", 1.6, "photo", 55),
        rec("P-122", "lean_deg", 4.0, "instrument", 55),
        rec("P-130", "shell_mm", 72, "instrument", 120), rec("P-130", "clearance_m", 2.4, "lidar", 20),
        rec("P-130", "clearance_m", 0.7, "photo", 12),
    ],
    "bridge": [
        rec("B-02", "deck_rating", 6, "instrument", 200), rec("B-02", "scour_m", 0.8, "lidar", 150, 40),
        rec("B-02", "section_loss", 8, "instrument", 200),
        rec("B-07", "deck_rating", 7, "instrument", 820), rec("B-07", "scour_m", 0.9, "statement", 60),
        rec("B-07", "section_loss", 11, "instrument", 300),
        rec("B-11", "deck_rating", 4, "lidar", 100), rec("B-11", "scour_m", 2.2, "instrument", 100, 30),
        rec("B-11", "section_loss", 9, "instrument", 100),
    ],
    "fiber": [
        rec("F-A1", "depth_cm", 76, "instrument", 30), rec("F-A1", "loss_db_km", 0.31, "instrument", 30, 900),
        rec("F-A1", "route_m", 1.2, "photo", 30),
        rec("F-A2", "depth_cm", 75, "statement", 20), rec("F-A2", "loss_db_km", 0.29, "instrument", 20, 500),
        rec("F-A2", "route_m", 0.8, "photo", 20, 480),
        rec("F-B4", "depth_cm", 71, "instrument", 45), rec("F-B4", "route_m", 2.4, "lidar", 45),
    ],
}
