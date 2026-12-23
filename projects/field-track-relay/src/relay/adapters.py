"""Turn each device's own report format into one common track."""

import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta

SOURCES = {
    "uas": {
        "name": "Drone detector",
        "mapping": {"id": "det_id", "lat": "latitude", "lon": "longitude", "scale": 1},
    },
    "survey": {
        "name": "Terrain survey",
        "mapping": {"id": "ref", "lat": "y", "lon": "x", "scale": 1},
    },
    "idcheck": {
        "name": "Identity checkpoint",
        "mapping": {"id": "event_id", "lat": "lat", "lon": "lng", "scale": 1},
    },
}

EXERCISE_START = datetime(2030, 1, 1, 6, 0, tzinfo=UTC)


class Rejected(ValueError):
    pass


def _field(report: dict, key: str) -> object:
    if key not in report:
        raise Rejected(f"the report has no field '{key}'. It sends: {', '.join(sorted(report))}")
    return report[key]


def _coordinate(report: dict, key: str, scale: float, limit: int, what: str) -> float:
    value = _field(report, key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Rejected(f"{what} field '{key}' is not a number")
    scaled = value / scale
    if not -limit <= scaled <= limit:
        raise Rejected(f"{what} {scaled:g} is outside -{limit} to {limit}. Check the divide-by value")
    return round(float(scaled), 6)


def _describe(source: str, report: dict) -> tuple[str, str, str, int]:
    """CoT type, map label, remark and priority (1 goes first)."""
    if source == "uas":
        return "a-u-A", "Unknown drone", f"confidence {report.get('confidence', 'not given')}", 1
    if source == "survey":
        hazard = str(report.get("hazard", "hazard"))[:60]
        return "b-m-p-s-m", hazard, str(report.get("note", ""))[:200], 1 if report.get("blocks_route") else 3
    result = str(report.get("result", "unknown"))[:20]
    return "a-u-G", f"ID check: {result}", f"lane {str(report.get('lane', '?'))[:8]}", 1 if result == "refer" else 3


def normalise(source: str, report: dict, mapping: dict, minute: int) -> dict:
    if source not in SOURCES:
        raise Rejected(f"unknown source '{source}'")
    report_id = str(_field(report, mapping["id"]))[:40]
    scale = mapping["scale"]
    cot_type, label, detail, priority = _describe(source, report)
    return {
        "uid": f"{source}.{report_id}",
        "source": source,
        "cot_type": cot_type,
        "lat": _coordinate(report, mapping["lat"], scale, 90, "latitude"),
        "lon": _coordinate(report, mapping["lon"], scale, 180, "longitude"),
        "label": label,
        "detail": detail,
        "observed_minute": minute,
        "priority": priority,
    }


def _stamp(minute: int) -> str:
    return (EXERCISE_START + timedelta(minutes=minute)).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_cot(track: dict) -> str:
    """Cursor on Target 2.0 event, the XML that TAK map clients read."""
    seen = track["observed_minute"]
    event = ET.Element(
        "event",
        version="2.0",
        uid=track["uid"],
        type=track["cot_type"],
        how="m-g",
        time=_stamp(seen),
        start=_stamp(seen),
        stale=_stamp(seen + 30),
    )
    ET.SubElement(event, "point", lat=str(track["lat"]), lon=str(track["lon"]), hae="9999999.0",
                  ce="9999999.0", le="9999999.0")
    detail = ET.SubElement(event, "detail")
    ET.SubElement(detail, "contact", callsign=track["label"])
    ET.SubElement(detail, "remarks").text = track["detail"]
    ET.indent(event)
    return ET.tostring(event, encoding="unicode")
