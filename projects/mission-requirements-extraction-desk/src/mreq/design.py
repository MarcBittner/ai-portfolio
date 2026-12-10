"""Deterministic bus sizing. Runs only on a complete, settled requirement set."""

from __future__ import annotations

from mreq.data import BUSES

MARGIN = 1.2


def _checks(bus: dict, r: dict[str, float]) -> list[dict]:
    mass, power = r["payload_mass_kg"] * MARGIN, r["payload_power_w"] * MARGIN
    lo, hi = bus["altitude_km"]
    return [
        {"name": "Mass with 20% margin", "ok": mass <= bus["payload_mass_kg"],
         "detail": f"needs {mass:.1f} kg, carries {bus['payload_mass_kg']} kg"},
        {"name": "Power with 20% margin", "ok": power <= bus["payload_power_w"],
         "detail": f"needs {power:.0f} W, supplies {bus['payload_power_w']} W"},
        {"name": "Pointing", "ok": bus["pointing_deg"] <= r["pointing_deg"],
         "detail": f"needs {r['pointing_deg']:g} deg, holds {bus['pointing_deg']:g} deg"},
        {"name": "Downlink", "ok": r["data_gb_per_day"] <= bus["data_gb_per_day"],
         "detail": f"needs {r['data_gb_per_day']:g} GB/day, returns {bus['data_gb_per_day']} GB/day"},
        {"name": "Altitude", "ok": lo <= r["orbit_altitude_km"] <= hi,
         "detail": f"needs {r['orbit_altitude_km']:g} km, rated {lo} to {hi} km"},
        {"name": "Design life", "ok": r["design_life_years"] <= bus["design_life_years"],
         "detail": f"needs {r['design_life_years']:g} years, rated {bus['design_life_years']} years"},
    ]


def size(requirements: dict[str, float]) -> dict:
    options = []
    for bus in BUSES:
        checks = _checks(bus, requirements)
        options.append({"id": bus["id"], "name": bus["name"], "fits": all(c["ok"] for c in checks), "checks": checks})
    # BUSES is ordered smallest first
    chosen = next((o["id"] for o in options if o["fits"]), None)
    return {"chosen": chosen, "options": options}
