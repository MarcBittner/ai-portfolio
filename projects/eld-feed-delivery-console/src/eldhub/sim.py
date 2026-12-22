"""Invented ELD providers, carriers and pings. Each provider has its own field names, units and time format."""
import random
from datetime import UTC, datetime, timedelta, timezone

CARRIERS = {"RoadLog": "Juniper Freight", "HaulSense": "Mesa Haulers", "NorthAxle": "Tamarack Lines"}
EASTERN = timezone(timedelta(hours=-5))

SPECS = {
    "RoadLog": {
        "fields": {"event_id": "id", "carrier": "fleet", "vehicle": "truck", "recorded_at": "ts", "lat": "lat",
                   "lon": "lng", "speed": "mph", "odometer": "odo_mi", "duty_status": "hos"},
        "speed_unit": "mph", "odometer_unit": "mi", "time_format": "iso8601",
        "duty_codes": {"D": "driving", "ON": "on_duty", "OFF": "off_duty", "SB": "sleeper"},
    },
    "HaulSense": {
        "fields": {"event_id": "messageId", "carrier": "account.name", "vehicle": "asset.unit",
                   "recorded_at": "epochMillis", "lat": "gps.latitude", "lon": "gps.longitude",
                   "speed": "gps.speedKph", "odometer": "asset.odometerMeters", "duty_status": "dutyStatus"},
        "speed_unit": "kmh", "odometer_unit": "m", "time_format": "epoch_ms",
        "duty_codes": {"1": "off_duty", "2": "sleeper", "3": "driving", "4": "on_duty"},
    },
}

# The starting point for the third provider: a half-written spec that the contract test has to reject.
DRAFT = {
    "fields": {"event_id": "uid", "carrier": "org", "vehicle": "unit_no", "recorded_at": "time",
               "lat": "pos.lat", "lon": "pos.lon", "speed": "pos.velocity", "odometer": "odometer",
               "duty_status": "status"},
    "speed_unit": "mph", "odometer_unit": "km", "time_format": "epoch_s",
    "duty_codes": {"DRIVE": "driving", "ONDUTY": "on_duty", "OFFDUTY": "off_duty"},
}


def ping(provider: str, seq: int, when: datetime, rng: random.Random) -> dict:
    truck = seq % 8
    lat, lon = round(33.9 + truck * 0.31 + rng.random() / 50, 5), round(-117.9 + truck * 0.47, 5)
    mph, miles = 40 + rng.random() * 28, 120_000 + truck * 9_000 + seq * 0.4
    duty = rng.choices(["driving", "on_duty", "off_duty", "sleeper"], [8, 2, 1, 1])[0]
    key = f"{provider[:2].upper()}-{int(when.timestamp() * 1000)}-{seq}"
    if provider == "RoadLog":
        return {"id": key, "fleet": CARRIERS[provider], "truck": f"JF-{101 + truck}",
                "ts": when.astimezone(EASTERN).isoformat(), "lat": lat, "lng": lon, "mph": round(mph, 1),
                "odo_mi": round(miles, 1),
                "hos": {"driving": "D", "on_duty": "ON", "off_duty": "OFF", "sleeper": "SB"}[duty]}
    if provider == "HaulSense":
        return {"messageId": key, "account": {"name": CARRIERS[provider]}, "asset":
                {"unit": f"MH-{201 + truck}", "odometerMeters": round(miles * 1609.344)},
                "epochMillis": int(when.timestamp() * 1000), "dutyStatus":
                {"off_duty": 1, "sleeper": 2, "driving": 3, "on_duty": 4}[duty],
                "gps": {"latitude": lat, "longitude": lon, "speedKph": round(mph * 1.609344, 1)}}
    return {"uid": key, "org": CARRIERS[provider], "unit_no": f"TL-{301 + truck}", "time": int(when.timestamp()),
            "pos": {"lat": lat, "lon": lon, "velocity": round(mph * 0.44704, 2)}, "odometer": round(miles * 1.609344, 1),
            "status": {"driving": "DRIVE", "on_duty": "ONDUTY", "off_duty": "OFFDUTY", "sleeper": "SLEEPER"}[duty]}


def samples() -> list[tuple[dict, dict]]:
    """Recorded payloads, each with the values the truck really reported. An adapter must reproduce them."""
    rng, start = random.Random(7), datetime(2026, 1, 5, 15, 0, tzinfo=UTC)
    out = []
    for i, status in enumerate(["DRIVE", "ONDUTY", "OFFDUTY", "SLEEPER"]):
        p = ping("NorthAxle", i, start + timedelta(seconds=30 * i), rng)
        p["status"] = status
        out.append((p, {"speed_mph": round(p["pos"]["velocity"] * 2.236936, 1),
                        "odometer_miles": round(p["odometer"] * 0.621371, 1)}))
    return out


def burst(size: int = 600, seed: int | None = None) -> list[tuple[str, dict]]:
    """One burst of webhook calls: three providers, about 5% redelivered, some late, one broken per 100."""
    rng = random.Random(seed)
    now = datetime.now(UTC)
    calls = []
    for i in range(size):
        provider = rng.choices(["RoadLog", "HaulSense", "NorthAxle"], [5, 4, 1])[0]
        late = rng.random() < 0.03
        when = now - timedelta(seconds=(size - i) // 10 + (900 if late else 0))
        payload = ping(provider, i, when, rng)
        if i % 100 == 41:
            payload = ping("RoadLog", i, when, rng)
            provider, payload["lat"] = "RoadLog", 412.0
        calls.append((provider, payload))
        if rng.random() < 0.05:
            calls.append((provider, payload))
    return calls
