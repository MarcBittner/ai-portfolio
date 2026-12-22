"""Rule-based troubleshooting: each cause has checks against the trend data, and the evidence is shown."""
from __future__ import annotations

from .plant import Config, Run

WORK = {
    "damper": "Stroke the return damper, replace the actuator or linkage, then re-run OQ-03.",
    "sensor": "Calibrate PT-101 against the reference gauge, record as-found and as-left, then re-run OQ-01.",
    "valve": "Free or replace the chilled water valve actuator, stroke 0 to 100 %, then re-run OQ-02.",
    "filter": "Schedule a HEPA filter change and integrity test before the fan reaches full speed.",
    "fan": "Lock out the air handler, replace the drive belt, confirm airflow, then re-run OQ-03.",
}


def diagnose(cfg: Config, run: Run) -> list[dict]:
    s = run.samples[-1]
    checks = {
        "damper": [
            ("Damper feedback differs from command by more than 10 %", abs(s.damper_pos - s.damper_cmd) > 10,
             f"command {s.damper_cmd:g} %, feedback {s.damper_pos:g} %"),
            ("Fan is working harder than its normal 55 %", s.fan_speed > 62, f"fan at {s.fan_speed:g} %"),
        ],
        "sensor": [
            ("Transmitter disagrees with the reference gauge by more than 3 Pa",
             abs(s.room_pressure - s.true_pressure) > 3, f"PT-101 {s.room_pressure:g} Pa, gauge {s.true_pressure:g} Pa"),
            ("True room pressure is below the limit while PT-101 looks normal", s.true_pressure < cfg.pressure_low,
             f"gauge {s.true_pressure:g} Pa"),
        ],
        "valve": [
            ("Supply air is above the alarm limit", s.supply_temp > cfg.temp_high, f"{s.supply_temp:g} C"),
            ("Loop is calling for more cooling than it gets", s.chw_valve > 80, f"valve command {s.chw_valve:g} %"),
        ],
        "filter": [
            ("Filter pressure drop is above 250 Pa", s.filter_dp > 250, f"{s.filter_dp:g} Pa"),
            ("Airflow is well below fan speed", s.fan_speed - s.airflow > 10,
             f"fan {s.fan_speed:g} %, airflow {s.airflow:g} %"),
        ],
        "fan": [
            ("Airflow is well below fan speed", s.fan_speed - s.airflow > 10,
             f"fan {s.fan_speed:g} %, airflow {s.airflow:g} %"),
            ("Filter pressure drop is normal", s.filter_dp <= 250, f"{s.filter_dp:g} Pa"),
        ],
    }
    out = []
    for key, rows in checks.items():
        passed = sum(ok for _, ok, _ in rows)
        out.append({
            "cause": key,
            "score": passed / len(rows),
            "checks": [{"check": c, "met": bool(ok), "evidence": e} for c, ok, e in rows],
            "work_order": WORK[key],
        })
    return sorted(out, key=lambda r: -r["score"])
