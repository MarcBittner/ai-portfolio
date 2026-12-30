"""Made-up plant, machines and readings. Nothing here comes from a real site."""
import math
import random

HOURS = 48


def series(seed, base, noise, start=HOURS, drift=0.0, wave=0.0):
    rng = random.Random(seed)
    out = []
    for h in range(HOURS):
        v = base + rng.uniform(-noise, noise) + max(0, h - start) * drift
        if wave and h >= start:
            v += wave * math.sin(h * 2.2)
        out.append(round(v, 2))
    return out


def signal(sid, name, unit, lo, hi, values, note):
    return {"id": sid, "name": name, "unit": unit, "lo": lo, "hi": hi, "values": values, "note": note}


RECS = [
    {
        "id": "R1", "asset": "Compressor K-201", "title": "Drive-end bearing is wearing", "severity": "high",
        "confidence": 86, "act_within": "36 hours",
        "action": "Plan a drive-end bearing replacement in the Thursday window and take an oil sample today.",
        "if_wait": "Bearing temperature reaches the trip limit of 95 °C in about 3 days at this rate.",
        "why": "Bearing temperature and vibration started rising in the same hour while load stayed flat.",
        "signals": [
            signal("E1", "Bearing temperature", "°C", 62, 72, series(1, 67, 1.2, 22, 0.55), "Above the normal band for the last 14 hours."),
            signal("E2", "Vibration", "mm/s", 1.5, 3.0, series(2, 2.2, 0.2, 22, 0.08), "Rising from the same hour as temperature."),
            signal("E3", "Motor load", "%", 70, 85, series(3, 78, 2.0), "Flat. Extra load does not explain the heat."),
        ],
        "against": "No oil analysis in the last 90 days, so contamination is not ruled out.",
        "other": "Blocked cooling water. Less likely: cooling water temperature is unchanged.",
        "check": "Take an oil sample and compare a handheld vibration reading at the drive end.",
    },
    {
        "id": "R2", "asset": "Pump P-104", "title": "Suction strainer is clogging", "severity": "medium",
        "confidence": 74, "act_within": "3 days",
        "action": "Switch to the standby pump and clean the suction strainer on P-104.",
        "if_wait": "Cavitation damage to the impeller becomes likely within a week.",
        "why": "Suction pressure is falling while discharge flow drops and noise grows.",
        "signals": [
            signal("E1", "Suction pressure", "bar", 1.8, 2.4, series(4, 2.1, 0.05, 18, -0.025), "Falling steadily, now well below the band."),
            signal("E2", "Discharge flow", "m³/h", 112, 128, series(5, 120, 2.0, 24, -0.55), "Down about 10 % against yesterday."),
            signal("E3", "Acoustic noise", "dB", 70, 80, series(6, 75, 1.0, 26, 0.3), "A pattern that fits early cavitation."),
        ],
        "against": "The strainer has no pressure-drop sensor, so the blockage is inferred.",
        "other": "Low level in the feed tank. Less likely: the tank level has not moved.",
        "check": "Read the local gauge on both sides of the strainer.",
    },
    {
        "id": "R3", "asset": "Exchanger E-310", "title": "Fouling is costing heat duty", "severity": "low",
        "confidence": 68, "act_within": "3 weeks",
        "action": "Add a cleaning of E-310 to the next planned stop.",
        "if_wait": "About 4 % more fuel in the upstream heater until it is cleaned.",
        "why": "Outlet temperature is slipping at steady flow, the usual shape of fouling.",
        "signals": [
            signal("E1", "Cold outlet temperature", "°C", 141, 149, series(7, 145, 0.8, 8, -0.14), "Slow, steady fall."),
            signal("E2", "Feed flow", "m³/h", 205, 225, series(8, 215, 3.0), "Steady, so flow does not explain it."),
        ],
        "against": "A drifting outlet thermocouple would look the same.",
        "other": "Feed composition change. Not checked: no lab result for this week.",
        "check": "Compare the outlet thermocouple with a handheld reading.",
    },
    {
        "id": "R4", "asset": "Cooling fan F-12", "title": "Possible blade imbalance", "severity": "medium",
        "confidence": 41, "act_within": "1 week",
        "action": "Inspect the fan blades and balance if needed.",
        "if_wait": "Unknown. If the reading is real, gearbox wear follows. If it is the sensor, nothing happens.",
        "why": "One vibration sensor jumps up and down; nothing else on the fan has changed.",
        "signals": [
            signal("E1", "Vibration, sensor A", "mm/s", 2.0, 4.5, series(9, 3.1, 0.3, 30, 0.0, 2.6), "Jumping up and down for the last 16 hours."),
            signal("E2", "Motor current", "A", 38, 44, series(10, 41, 0.8), "Unchanged. A real imbalance often shows here too."),
        ],
        "against": "The second vibration sensor is out of service, so nothing confirms the jumps.",
        "other": "Loose sensor mounting. About as likely as imbalance.",
        "check": "Tighten and check sensor A before opening the fan.",
    },
]
