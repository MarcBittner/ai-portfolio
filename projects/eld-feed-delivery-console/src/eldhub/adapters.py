"""An integration is data: where each canonical field sits in a provider payload, and how to convert it."""
from datetime import UTC, datetime

DUTY = {"driving", "on_duty", "off_duty", "sleeper"}
REQUIRED = ("event_id", "carrier", "vehicle", "recorded_at", "lat", "lon", "speed", "odometer", "duty_status")
FACTORS = {"speed": {"mph": 1.0, "kmh": 0.621371, "mps": 2.236936},
           "odometer": {"mi": 1.0, "km": 0.621371, "m": 0.000621371}}
TIME_FORMATS = ("iso8601", "epoch_s", "epoch_ms")


class BadSpec(ValueError):
    pass


class BadPayload(ValueError):
    pass


def check_spec(spec: dict) -> None:
    fields = spec.get("fields")
    if not isinstance(fields, dict):
        raise BadSpec("spec needs a 'fields' object")
    missing = [f for f in REQUIRED if not isinstance(fields.get(f), str)]
    if missing:
        raise BadSpec("no source path for: " + ", ".join(missing))
    for key in ("speed", "odometer"):
        if spec.get(f"{key}_unit") not in FACTORS[key]:
            raise BadSpec(f"{key}_unit must be one of: {', '.join(FACTORS[key])}")
    if spec.get("time_format") not in TIME_FORMATS:
        raise BadSpec(f"time_format must be one of: {', '.join(TIME_FORMATS)}")
    codes = spec.get("duty_codes")
    if not isinstance(codes, dict) or not codes or not set(codes.values()) <= DUTY:
        raise BadSpec(f"duty_codes must map provider codes to: {', '.join(sorted(DUTY))}")


def pick(payload, path: str):
    for part in path.split("."):
        if not isinstance(payload, dict) or part not in payload:
            raise BadPayload(f"missing {path}")
        payload = payload[part]
    return payload


def number(value, name: str, low: float, high: float) -> float:
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise BadPayload(f"{name} is not a number: {value!r}") from None
    if not low <= n <= high:
        raise BadPayload(f"{name} out of range: {n:g}")
    return n


def instant(value, fmt: str) -> datetime:
    try:
        if fmt == "iso8601":
            t = datetime.fromisoformat(value)
            if t.tzinfo is None:
                raise BadPayload(f"recorded_at has no time zone: {value}")
            return t.astimezone(UTC)
        return datetime.fromtimestamp(float(value) / (1000 if fmt == "epoch_ms" else 1), UTC)
    except (TypeError, ValueError, OverflowError, OSError) as ex:
        if isinstance(ex, BadPayload):
            raise
        raise BadPayload(f"recorded_at is not {fmt}: {value!r}") from None


def normalize(spec: dict, payload: dict) -> dict:
    f = spec["fields"]
    code = str(pick(payload, f["duty_status"]))
    if code not in spec["duty_codes"]:
        raise BadPayload(f"unknown duty status code {code!r}")
    speed = number(pick(payload, f["speed"]), "speed", 0, 1000) * FACTORS["speed"][spec["speed_unit"]]
    miles = number(pick(payload, f["odometer"]), "odometer", 0, 1e11) * FACTORS["odometer"][spec["odometer_unit"]]
    return {
        "carrier": str(pick(payload, f["carrier"])),
        "vehicle": str(pick(payload, f["vehicle"])),
        "recorded_at": instant(pick(payload, f["recorded_at"]), spec["time_format"]),
        "lat": number(pick(payload, f["lat"]), "lat", -90, 90),
        "lon": number(pick(payload, f["lon"]), "lon", -180, 180),
        "speed_mph": round(number(speed, "speed_mph", 0, 120), 1),
        "odometer_miles": round(miles, 1),
        "duty_status": spec["duty_codes"][code],
    }
