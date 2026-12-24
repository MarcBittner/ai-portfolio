"""Invented captures. Each stream is listed in delivery order."""

FIXES = {
    "stable_identity": "Identify a device by site and MAC address, not by IP address",
    "idempotent": "Skip an event ID that was already processed",
    "event_time": "Keep the firmware reading with the newest observation time",
}

_DEVICES = {
    "plc1": ("Water Plant North", "00:1d:9c:4a:11:02", "10.20.4.11", "PLC-INTAKE-01"),
    "plc2": ("Water Plant North", "00:1d:9c:4a:11:07", "10.20.4.12", "PLC-DOSING-02"),
    "hmi": ("Water Plant North", "00:80:f4:2b:90:15", "10.20.4.30", "HMI-CONTROL-ROOM"),
    "rtu": ("Substation East", "00:30:a7:19:5c:44", "10.55.1.8", "RTU-FEEDER-3"),
    "relay": ("Substation East", "00:30:a7:19:5c:51", "10.55.1.9", "RELAY-BUS-A"),
}


def _ev(n, device, kind, minute, partition, offset, **extra):
    site, mac, ip, host = _DEVICES[device]
    event = {"id": f"evt-{n}", "kind": kind, "partition": partition, "offset": offset,
             "observed_at": f"2026-03-02T08:{minute:02d}:00Z", "site": site, "mac": mac, "ip": ip, "hostname": host}
    return {**event, **extra}


def _baseline(start):
    return [
        _ev(start, "plc1", "seen", 0, 0, 40),
        _ev(start + 1, "plc2", "seen", 1, 0, 41),
        _ev(start + 2, "rtu", "seen", 2, 1, 17),
        _ev(start + 3, "hmi", "firmware", 3, 0, 42, firmware="7.1", fixed_in="7.0"),
        _ev(start + 4, "relay", "seen", 4, 1, 18),
    ]


def _identity():
    moved = "10.20.4.57"
    return _baseline(100) + [
        _ev(105, "plc1", "seen", 9, 0, 43),
        _ev(106, "plc2", "seen", 12, 0, 44, ip=moved),
        _ev(107, "rtu", "seen", 13, 1, 19),
        _ev(108, "plc2", "seen", 15, 0, 45, ip=moved),
    ]


def _redelivery():
    peer = "203.0.113.24"
    call = _ev(206, "rtu", "connection", 10, 1, 20, peer=peer)
    seen = _ev(207, "relay", "seen", 11, 1, 21)
    return _baseline(200) + [
        _ev(205, "plc1", "seen", 9, 0, 43),
        call,
        seen,
        {"id": "rb-1", "kind": "rebalance", "partition": 1, "offset": 20, "observed_at": "2026-03-02T08:12:00Z"},
        call,
        seen,
        _ev(208, "hmi", "seen", 14, 0, 44),
    ]


def _late():
    return _baseline(300) + [
        _ev(305, "rtu", "firmware", 6, 1, 19, firmware="4.2", fixed_in="4.10"),
        _ev(306, "rtu", "firmware", 30, 0, 43, firmware="4.10", fixed_in="4.10"),
        _ev(307, "plc1", "seen", 31, 0, 44),
        _ev(308, "rtu", "firmware", 8, 1, 20, firmware="4.2", fixed_in="4.10"),
        _ev(309, "hmi", "seen", 33, 0, 45),
    ]


TICKETS = [
    {
        "id": "FED-1041",
        "title": "One dosing controller is listed twice",
        "report": "After the maintenance restart, PLC-DOSING-02 shows up as two assets. Asset counts in the audit "
                  "export no longer match the plant's equipment list.",
        "expected": "One physical device has one asset record.",
        "events": _identity(),
    },
    {
        "id": "FED-1057",
        "title": "The same outbound connection alerted twice",
        "report": "The feeder RTU raised two 'new external connection' alerts with the same time stamp. The SOC "
                  "opened two incidents for one connection.",
        "expected": "One event raises at most one alert.",
        "events": _redelivery(),
    },
    {
        "id": "FED-1062",
        "title": "A patched RTU shows as vulnerable again",
        "report": "RTU-FEEDER-3 was upgraded to firmware 4.10. An hour later the console lists it on 4.2 with the "
                  "vulnerability reopened.",
        "expected": "An asset shows the firmware from its newest observation.",
        "events": _late(),
    },
]

# Traffic with no defect in it: a fix must not change what this shows.
CLEAN = {"id": "CLEAN", "title": "Ordinary traffic, no reported defect",
         "events": _baseline(400) + [_ev(405, "plc1", "firmware", 20, 0, 43, firmware="2.3", fixed_in="2.0")]}
