"""Fictional people, field systems and policy."""

PEOPLE = {
    "tech-maya": {"name": "Maya (field technician)", "role": "field-tech"},
    "ops-jon": {"name": "Jon (field operations lead)", "role": "ops-lead"},
    "contractor-eli": {"name": "Eli (radar contractor)", "role": "radar-contractor"},
    "sci-priya": {"name": "Priya (research scientist)", "role": "scientist"},
}

STATIONS = {
    "ridge-ground-station": {"name": "Ridge ground control station", "address": "100.64.0.11"},
    "valley-radar-trailer": {"name": "Valley radar trailer", "address": "100.64.0.12"},
    "basin-sensor-gateway": {"name": "Basin sensor gateway", "address": "100.64.0.13"},
}

# role -> station -> highest mode the role may ever hold there
ROLES = {
    "field-tech": {"ridge-ground-station": "change", "basin-sensor-gateway": "change"},
    "ops-lead": {s: "change" for s in STATIONS},
    "radar-contractor": {"valley-radar-trailer": "change"},
    "scientist": {"basin-sensor-gateway": "read", "valley-radar-trailer": "read"},
}

APPROVERS = {"ops-lead"}

ACTIONS = {
    "read-telemetry": "read",
    "pull-flight-logs": "read",
    "restart-uplink": "change",
    "push-config": "change",
}

MAX_MINUTES = {"read": 480, "change": 120}
STALE_AFTER_MINUTES = 240
