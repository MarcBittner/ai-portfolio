"""One invented week of three meters, generated the same way every time, with the faults real feeds have."""

from datetime import datetime, timedelta

FIRST = datetime.fromisoformat("2026-12-14T00:00:00-05:00")
STEP = timedelta(minutes=5)

_SHIFT = {"timezone": "America/New_York", "work_start": "07:00", "work_end": "18:00", "work_days": [0, 1, 2, 3, 4]}
METERS = [
    {"id": "harbor-tower", "name": "Harbor tower (construction site)", "night_lpm": 8, "burst_lpm": 150, **_SHIFT},
    {"id": "elm-offices", "name": "Elm Street offices", "night_lpm": 8, "burst_lpm": 150, **_SHIFT},
    {"id": "cold-store", "name": "Cold store (cooling tower)", "night_lpm": 12, "burst_lpm": 150, **_SHIFT,
     "work_start": "06:00", "work_days": [0, 1, 2, 3, 4, 5, 6]},
]
DEVICES = [
    {"meter_id": "harbor-tower", "serial": "HT-2210", "litres_per_pulse": 10},
    {"meter_id": "elm-offices", "serial": "EL-0473", "litres_per_pulse": 1},
    {"meter_id": "cold-store", "serial": "CS-8801", "litres_per_pulse": 10},
]
SWAPPED_DEVICE = {"meter_id": "elm-offices", "serial": "EL-9120", "litres_per_pulse": 10}
CURING_WINDOW = {
    "meter_id": "harbor-tower",
    "label": "Slab curing",
    "start": "2026-12-18T20:00:00-05:00",
    "end": "2026-12-18T23:00:00-05:00",
    "max_lpm": 30,
}
SITE_NOTE = {
    "meter_id": "harbor-tower",
    "text": "Site manager: Friday evening was slab curing, hoses on until 23:00. It was planned.",
}
# What the site teams found afterwards. Only the rule test reads this.
LEAKS = [
    {"meter_id": "elm-offices", "start": "2026-12-16T23:00:00-05:00", "end": "2026-12-17T06:30:00-05:00",
     "lpm": 18, "what": "stuck toilet valve"},
    {"meter_id": "cold-store", "start": "2026-12-19T01:00:00-05:00", "end": "2026-12-19T02:30:00-05:00",
     "lpm": 90, "what": "failed pipe joint"},
]


def _at(day: int, clock: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-{day}T{clock}:00-05:00")


def _working(t: datetime) -> bool:
    return t.weekday() < 5 and 7 <= t.hour < 18


def _litres_per_minute(meter: str, t: datetime) -> int:
    wobble = (36, 40, 44, 40)[t.minute // 5 % 4]
    if meter == "harbor-tower":
        if _at(18, "20:00") <= t < _at(18, "23:00"):
            return 24
        return wobble if _working(t) else 0
    if meter == "elm-offices":
        if _at(16, "23:00") <= t < _at(17, "06:30"):
            return 18
        if _at(14, "20:00") <= t < _at(14, "20:40"):
            return 15  # night cleaners
        return 20 if _working(t) else 0
    if _at(19, "01:00") <= t < _at(19, "02:30"):
        return 90
    return 20 if 6 <= t.hour < 18 else 6


def _meter_rows(meter: str, serial: str, counter: int) -> list:
    rows, pulses_each = [], {d["serial"]: d["litres_per_pulse"] for d in [*DEVICES, SWAPPED_DEVICE]}
    for n in range(7 * 288 + 1):
        t = FIRST + n * STEP
        if n:
            counter = (counter + _litres_per_minute(meter, t - STEP) * 5 // pulses_each[serial]) % 65536
        if meter == "harbor-tower":
            if t == _at(17, "02:10"):
                counter = 0  # gateway power cycle
            if _at(15, "10:00") < t < _at(15, "13:00"):
                continue  # gateway offline, the register keeps counting
        if meter == "elm-offices" and t == _at(16, "14:00"):
            serial, counter = SWAPPED_DEVICE["serial"], 0  # meter replaced, nobody told the platform
        rows.append([meter, serial, t, counter])
    return rows


def readings_csv() -> str:
    cold = _meter_rows("cold-store", "CS-8801", 1000)
    index = {row[2]: i for i, row in enumerate(cold)}
    cold[index[_at(14, "22:00")]][3] += 30_000
    for clock in ("09:00", "13:00", "16:00"):
        i = index[_at(17, clock)]
        cold[i], cold[i + 1] = cold[i + 1], cold[i]
    noon = index[_at(16, "12:00")]
    cold.insert(noon + 1, [*cold[noon][:3], cold[noon][3] + 3])
    resend = index[_at(15, "08:00")] + 1
    for i in range(resend + 5, resend - 1, -1):
        cold.insert(i + 1, list(cold[i]))
    rows = _meter_rows("harbor-tower", "HT-2210", 65_000) + _meter_rows("elm-offices", "EL-0473", 12_000) + cold
    lines = ["meter_id,device_serial,ts,counter"]
    lines += [f"{meter},{serial},{t.isoformat()},{counter}" for meter, serial, t, counter in rows]
    return "\n".join(lines) + "\n"
