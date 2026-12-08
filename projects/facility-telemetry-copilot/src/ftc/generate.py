"""Synthetic incidents: 120 one-minute samples per tag, regenerated from (scenario, seed)."""
from __future__ import annotations

import random

N = 120
START_MIN = 8 * 60

EQUIPMENT = {
    "CDU-3": {"doc": "CDU-100", "label": "Coolant distribution unit 3", "fed_by": ["CH-1"]},
    "CH-1": {"doc": "CH-200", "label": "Chiller 1", "fed_by": []},
    "CH-2": {"doc": "CH-200", "label": "Chiller 2", "fed_by": []},
    "CH-3": {"doc": "CH-200", "label": "Chiller 3 (standby)", "fed_by": []},
    "CRAH-4": {"doc": "CRAH-50", "label": "Air handler 4, hall B", "fed_by": ["CH-2"]},
    "CRAH-5": {"doc": "CRAH-50", "label": "Air handler 5, hall B", "fed_by": ["CH-2"]},
    "CRAH-6": {"doc": "CRAH-50", "label": "Air handler 6, hall C", "fed_by": ["CH-1"]},
    "UPS-A": {"doc": "UPS-500", "label": "UPS A", "fed_by": []},
    "UPS-B": {"doc": "UPS-500", "label": "UPS B", "fed_by": []},
    "GEN-1": {"doc": "GEN-2000", "label": "Standby generator 1", "fed_by": []},
    "R12": {"doc": "SITE-OPS", "label": "Rack row 12", "fed_by": ["CRAH-5"]},
}

DISTRACTORS = [
    ("CRAH-2", "maintenance", "Filter inspection completed, no findings"),
    ("BMS", "info", "Nightly BMS backup completed"),
    ("CRAH-6", "config_change", "Fan curve table updated (vendor patch 2.4.1)"),
    ("UPS-B", "info", "Battery self-test passed"),
    ("CH-1", "info", "Chiller rotation: lead and lag swapped"),
]


def hhmm(t: int) -> str:
    m = START_MIN + t
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


def _tag(eq, name, unit, desc, kind, nom, sd, lo=None, hi=None, ref=None, test_max=None, group=None):
    return {"id": f"{eq}.{name}", "eq": eq, "unit": unit, "desc": desc, "kind": kind, "nom": nom,
            "sd": sd, "lo": lo, "hi": hi, "limit_ref": ref, "test_max": test_max, "group": group}


def _series(rng, spec, shape=None, noisef=1.0):
    out = []
    for i in range(N):
        v = spec["nom"] + (shape(i) if shape else 0.0) + rng.gauss(0, spec["sd"] * noisef)
        out.append(round(v, 3))
    return out


def _ramp(i, t0, dur, amp):
    if i < t0:
        return 0.0
    return amp * min(1.0, (i - t0) / dur) if dur > 0 else amp


def _first_violation(x, spec):
    for i, v in enumerate(x):
        if (spec["hi"] is not None and v > spec["hi"]) or (spec["lo"] is not None and v < spec["lo"]):
            return i
    return None


def _scenario_cdu(rng, mag):
    o = rng.randint(62, 85)
    drop = 52 if mag == 1 else rng.uniform(40, 58)
    flow_drop = 190 * drop / 52 if mag == 1 else max(150.0, 190 * drop / 52)
    tags = [
        (_tag("CDU-3", "dp_kpa", "kPa", "secondary differential pressure", "pressure", 182, 1.8, 150, 220, "CDU-100/3.1"),
         lambda i: -_ramp(i, o, 1, drop)),
        (_tag("CDU-3", "flow_lpm", "L/min", "secondary flow", "flow", 910, 7, 780, None, "CDU-100/3.1"),
         lambda i: -_ramp(i, o, 3, flow_drop)),
        (_tag("CDU-3", "pump_cmd_pct", "%", "pump speed command", "speed", 62, 0.15), lambda i: -_ramp(i, o, 0, 14)),
        (_tag("CDU-3", "supply_c", "C", "secondary supply temperature", "temp", 31.5, 0.12, None, 35, "CDU-100/3.1"),
         lambda i: _ramp(i, o + 3, 8, 3.2)),
        (_tag("CH-1", "chw_supply_c", "C", "chilled water supply", "temp", 6.5, 0.08, 5.5, 7.2, "CH-200/3.1"), None),
    ]
    events = [(o - 1, "CDU-3", "config_change",
               "Commissioning step L3-14: pump speed setpoint changed 62 -> 48 % (user commissioning-bot)"),
              (o - 2, "CRAH-6", "config_change", "Fan curve table updated (vendor patch 2.4.1)")]
    return "CDU-3.dp_kpa", tags, events, o


def _scenario_ups(rng, mag):
    e1 = rng.randint(48, 58)
    e2 = e1 + rng.randint(12, 16)
    e3 = e2 + rng.randint(12, 16)
    inc = [10.8, 11.4, 12.3] if mag == 1 else [rng.uniform(10.5, 13) for _ in range(3)]

    def load(i):
        return sum(_ramp(i, t, 3, d) for t, d in zip((e1, e2, e3), inc, strict=True))
    tags = [
        (_tag("UPS-A", "load_pct", "%", "output load", "load", 61, 0.35, None, 90, "UPS-500/3.1"), load),
        (_tag("UPS-A", "battery_c", "C", "battery cabinet temperature", "temp", 24.5, 0.1, None, 30, "UPS-500/3.1"), None),
        (_tag("UPS-A", "input_v", "V", "input voltage", "voltage", 480, 0.6, 456, 504, "UPS-500/3.1"), None),
        (_tag("UPS-B", "load_pct", "%", "partner UPS load", "load", 48, 0.35, None, 90, "UPS-500/3.1"), None),
    ]
    events = [(t, "UPS-A", "energise", f"Commissioning step: energise GPU row R{k}")
              for t, k in zip((e1, e2, e3), (5, 6, 7), strict=True)]
    return "UPS-A.load_pct", tags, events, e1


def _scenario_crah(rng, mag):
    o = rng.randint(62, 85)
    rise = 5.0 if mag == 1 else rng.uniform(3.6, 6.0)
    tags = [
        (_tag("CRAH-4", "supply_air_c", "C", "supply air temperature", "temp", 21.5, 0.15, 18, 25, "CRAH-50/3.1"),
         lambda i: _ramp(i, o + 2, 10, rise)),
        (_tag("CRAH-4", "chw_in_c", "C", "chilled water inlet temperature", "temp", 7.0, 0.08, None, 9, "CRAH-50/3.1"),
         lambda i: _ramp(i, o - 1, 6, rise * 0.9)),
        (_tag("CRAH-4", "valve_pct", "%", "chilled water valve position", "valve", 48, 0.5),
         lambda i: _ramp(i, o, 8, 52)),
        (_tag("CRAH-4", "fan_pct", "%", "fan speed", "speed", 55, 0.4, 20, 100, "CRAH-50/3.1"), None),
        (_tag("CH-2", "status", "1=run", "chiller run status", "status", 1, 0.0), lambda i: -_ramp(i, o - 3, 0, 1)),
        (_tag("CH-2", "chw_supply_c", "C", "chilled water supply", "temp", 6.6, 0.07, 5.5, 7.2, "CH-200/3.1"),
         lambda i: _ramp(i, o - 2, 6, rise * 0.95)),
        (_tag("CH-3", "status", "1=run", "standby chiller run status", "status", 0, 0.0), None),
    ]
    events = [(o - 3, "CH-2", "trip", "CH-2 tripped: high condenser pressure (lockout)")]
    return "CRAH-4.supply_air_c", tags, events, o


def _scenario_gen(rng, mag):
    o = rng.randint(58, 78)
    peak = 463 if mag == 1 else rng.uniform(452, 470)
    tags = [
        (_tag("GEN-1", "exhaust_c", "C", "exhaust temperature", "temp", 62, 0.6, None, 450, "GEN-2000/3.1", test_max=480),
         lambda i: _ramp(i, o, 14, peak - 62)),
        (_tag("GEN-1", "load_kw", "kW", "electrical load", "load", 5, 0.4), lambda i: _ramp(i, o, 6, 1095)),
        (_tag("GEN-1", "coolant_c", "C", "coolant temperature", "temp", 78, 0.3, None, 95, "GEN-2000/3.1"),
         lambda i: _ramp(i, o, 16, 9.5)),
    ]
    events = [(o - 2, "GEN-1", "planned_test",
               f"Monthly load-bank test, work order WO-1187, window {hhmm(o - 2)}-{hhmm(o + 50)}")]
    return "GEN-1.exhaust_c", tags, events, o


def _scenario_sensor(rng, mag):
    o = rng.randint(98, 112)
    width = rng.choice([1, 2])
    peak = 64 if mag == 1 else rng.uniform(52, 75)
    tags = [
        (_tag("R12", "t2_inlet_c", "C", "rack 12 position 2 inlet temperature", "temp", 23.8, 0.15, None, 27, "SITE-OPS/3.2",
              group="inlet"),
         lambda i: (peak - 23.8) if o <= i < o + width else 0.0),
        (_tag("R12", "t1_inlet_c", "C", "rack 12 position 1 inlet temperature", "temp", 24.1, 0.15, None, 27, group="inlet"),
         None),
        (_tag("R12", "t3_inlet_c", "C", "rack 12 position 3 inlet temperature", "temp", 23.6, 0.15, None, 27, group="inlet"),
         None),
        (_tag("R12", "pdu_kw", "kW", "row power draw", "load", 18, 0.25), None),
        (_tag("CRAH-5", "supply_air_c", "C", "supply air temperature", "temp", 21.2, 0.12, 18, 25, "CRAH-50/3.1"), None),
    ]
    return "R12.t2_inlet_c", tags, [], o


def _scenario_fouling(rng, mag):
    d = rng.randint(44, 52)
    k = 1.0 if mag == 1 else rng.uniform(0.85, 1.15)
    span = N - d
    tags = [
        (_tag("CH-2", "chw_supply_c", "C", "chilled water supply", "temp", 6.5, 0.08, 5.5, 7.2, "CH-200/3.1"),
         lambda i: _ramp(i, d, span, 0.95 * k)),
        (_tag("CH-2", "cond_approach_c", "C", "condenser approach temperature", "temp", 3.0, 0.05, None, 5.0, "CH-200/3.1"),
         lambda i: _ramp(i, d, span, 1.55 * k)),
        (_tag("CH-2", "kw_per_ton", "kW/ton", "chiller efficiency", "eff", 0.55, 0.004, None, 0.65, "CH-200/3.1"),
         lambda i: _ramp(i, d, span, 0.115 * k)),
        (_tag("CH-2", "cond_flow_lps", "L/s", "condenser water flow", "flow", 62, 0.5), None),
    ]
    return "CH-2.chw_supply_c", tags, [], d


SCENARIOS = {
    "cdu-setpoint": (_scenario_cdu, "setpoint_change"),
    "ups-saturation": (_scenario_ups, "capacity_saturation"),
    "crah-upstream": (_scenario_crah, "upstream_failure"),
    "gen-loadbank": (_scenario_gen, "planned_test"),
    "rack-sensor-spike": (_scenario_sensor, "sensor_fault"),
    "chiller-fouling": (_scenario_fouling, "condenser_fouling"),
}
GUIDED = ["cdu-setpoint", "gen-loadbank", "rack-sensor-spike"]


def build(scenario: str, seed: int = 0) -> dict:
    fn, cause = SCENARIOS[scenario]
    rng = random.Random(f"{scenario}:{seed}")
    mag = 1 if seed == 0 else 0
    noisef = 1.0 if seed == 0 else rng.uniform(0.8, 2.0)
    alarm_tag, specs, events, key_t = fn(rng, mag)
    tags, eqs = {}, set()
    for spec, shape in specs:
        spec = dict(spec)
        spec["series"] = _series(rng, spec, shape, noisef if spec["sd"] > 0 else 1.0)
        tags[spec.pop("id")] = spec
        eqs.add(spec["eq"])
    key = set(t for t, *_ in events) | {key_t}
    pool = [d for d in DISTRACTORS if d[0] not in eqs]
    rng.shuffle(pool)
    for eq, kind, text in pool[:2]:
        for _ in range(20):
            t = rng.randint(6, N - 8)
            if all(abs(t - k) > 10 for k in key):
                events.append((t, eq, kind, text))
                key.add(t)
                break
    evs = [{"n": n, "t": t, "time": hhmm(t), "eq": eq, "kind": kind, "text": text}
           for n, (t, eq, kind, text) in enumerate(sorted(events, key=lambda e: (e[0], e[1])), 1)]
    for e in evs:
        if e["kind"] == "planned_test":
            e["window"] = [e["t"], e["t"] + 52]
    spec = tags[alarm_tag]
    at = _first_violation(spec["series"], spec)
    unit = spec["unit"]
    side = "high" if spec["hi"] is not None and spec["series"][at] > spec["hi"] else "low"
    alarm = {"tag": alarm_tag, "t": at, "time": hhmm(at),
             "value": spec["series"][at], "text": f"{spec['desc']} {side} on {spec['eq']}: "
                                                  f"{spec['series'][at]} {unit} at {hhmm(at)}"}
    return {"id": scenario, "seed": seed, "n": N, "now": N - 1, "now_time": hhmm(N - 1), "alarm": alarm,
            "equipment": {e: EQUIPMENT[e] for e in sorted(eqs | {u for e in eqs for u in EQUIPMENT[e]["fed_by"]})},
            "tags": tags, "events": evs, "truth": cause}


def catalog() -> list[dict]:
    out = []
    for sid in SCENARIOS:
        inc = build(sid, 0)
        out.append({"id": sid, "alarm": inc["alarm"]["text"], "guided": sid in GUIDED})
    return out
