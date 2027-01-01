"""Log lines of one alert: which machine wrote each, and the number it is cited by."""

import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
SENSOR = "SENSOR-1"
LOGS = ("signins", "programs", "connections")
PREFIX = {"signins": "S", "programs": "P", "connections": "N"}
MACHINE_AT = {"192.0.2.10": "FS01", "198.51.100.20": "BK02", "198.51.100.30": "WEB03"}


def writer(line: dict) -> str:
    # Windows events name their computer; the only other writer is the sensor.
    return line.get("Computer", SENSOR)


def when(line: dict) -> str:
    return line.get("TimeCreated") or line.get("UtcTime") or line["ts"]


def load_alerts() -> dict[str, dict]:
    return {a["id"]: a for a in json.loads((DATA / "alerts.json").read_text())}


def load_truth() -> dict[str, dict]:
    return json.loads((DATA / "truth.json").read_text())


def numbered(alert: dict, false_in: str | None = None) -> dict[str, dict[str, dict]]:
    """The three logs with line numbers in time order. `false_in` adds that log's false line."""
    out = {}
    for log in LOGS:
        lines = list(alert["logs"][log])
        if log == false_in:
            lines.append(alert["false"][log])
        lines.sort(key=when)
        out[log] = {f"{PREFIX[log]}{i}": line for i, line in enumerate(lines, 1)}
    return out


def flat(logs: dict[str, dict[str, dict]]) -> dict[str, dict]:
    return {k: v for log in logs.values() for k, v in log.items()}


def false_id(alert: dict, logs: dict, false_in: str) -> str:
    return next(k for k, v in logs[false_in].items() if v == alert["false"][false_in])
