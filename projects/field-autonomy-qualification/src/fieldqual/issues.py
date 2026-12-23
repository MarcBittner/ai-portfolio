"""Field issues and the requirement each one becomes."""

from .model import CONDITIONS, RANGE_M, Design, false_stops, stop_distance

ISSUES = [
    {
        "id": "FI-31",
        "title": "Machine stops for its own dust at headland turns",
        "condition": "dust",
        "measure": "false_stops",
        "limit": 0.5,
        "root_cause": "The turn drives back into the dust cloud. One headland case was hidden in the field average.",
        "method": "Field trial: 200 headland turns in dry soil, count stops with no obstacle",
        "text": "During a headland turn in heavy dust, the machine shall make no more than 0.5 false stops "
        "per 100 acres.",
    },
    {
        "id": "FI-34",
        "title": "Kneeling person seen late in standing corn residue",
        "condition": "residue",
        "measure": "margin",
        "limit": 2.5,
        "range_factor": 0.7,
        "root_cause": "The requirement named a standing person only. A kneeling person is partly hidden.",
        "method": "Track test: kneeling target in residue, 100 approaches at field speed",
        "text": "In tall crop residue, the machine shall stop for a kneeling person with at least 2.5 m to spare.",
    },
    {
        "id": "FI-37",
        "title": "Late stop for a parked truck facing a low sun",
        "condition": "low_sun",
        "measure": "margin",
        "limit": 2.0,
        "range_factor": 0.65,
        "root_cause": "Camera glare. A limit of the sensor with no component fault (SOTIF triggering condition).",
        "method": "Track test: approaches into sun below 10 degrees elevation",
        "text": "Heading into a sun below 10 degrees, the machine shall stop for an obstacle with at least "
        "2.0 m to spare.",
    },
]


def check(issue: dict, design: Design) -> dict:
    if issue["measure"] == "margin":
        seen_at = RANGE_M[design.sensors][issue["condition"]] * issue["range_factor"]
        value = seen_at - stop_distance(design.speed_mph, design.frames)
        passed, unit = value >= issue["limit"], "m to spare"
    else:
        value = false_stops(design, issue["condition"])
        passed, unit = value <= issue["limit"], "false stops per 100 acres"
    return {
        **issue,
        "condition_name": CONDITIONS[issue["condition"]],
        "value": round(value, 2),
        "unit": unit,
        "result": "Pass" if passed else "Fail",
    }
