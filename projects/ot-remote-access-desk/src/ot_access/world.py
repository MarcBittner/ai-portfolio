"""A fictional water treatment site. Every device, person and ticket is invented."""

DEVICES = {
    "pump-plc-2": {
        "name": "Intake pump PLC 2", "zone": "process", "safety": False,
        "registers": {
            "speed_setpoint_pct": {"value": 62, "writable": True, "min": 30, "max": 85},
            "discharge_pressure_psi": {"value": 71, "writable": False},
        },
    },
    "dosing-plc-1": {
        "name": "Chlorine dosing PLC 1", "zone": "process", "safety": False,
        "registers": {
            "dose_setpoint_mg_l": {"value": 1.8, "writable": True, "min": 0.5, "max": 3.0},
            "residual_mg_l": {"value": 1.6, "writable": False},
        },
    },
    "historian-1": {
        "name": "Plant historian", "zone": "supervisory", "safety": False,
        "registers": {"retention_days": {"value": 365, "writable": True, "min": 90, "max": 730}},
    },
    "safety-plc": {
        "name": "Safety shutdown controller", "zone": "safety", "safety": True,
        "registers": {
            "high_pressure_trip_psi": {"value": 110, "writable": True, "min": 100, "max": 120},
        },
    },
}

PEOPLE = {
    "vendor-ana": {"name": "Ana (pump vendor technician)", "kind": "vendor", "devices": ["pump-plc-2"]},
    "eng-raj": {"name": "Raj (controls engineer)", "kind": "staff", "devices": ["pump-plc-2", "dosing-plc-1", "historian-1", "safety-plc"]},
    "op-lee": {"name": "Lee (shift operator)", "kind": "operator", "devices": []},
}

TICKETS = {
    "WO-4411": {"device": "pump-plc-2", "open": True, "title": "Pump 2 vibration at high speed"},
    "WO-4420": {"device": "dosing-plc-1", "open": True, "title": "Residual drifting low overnight"},
    "WO-4398": {"device": "historian-1", "open": False, "title": "Disk alert (closed)"},
    "WO-4425": {"device": "safety-plc", "open": True, "title": "Annual trip test paperwork"},
}

MAX_MINUTES = {"read": 60, "write": 30}
