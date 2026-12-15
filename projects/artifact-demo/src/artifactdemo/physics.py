"""Electrical checks. Every number shown to a reviewer is computed here."""

from __future__ import annotations

import copy
import re

AMBIENT_C = 50.0
TJ_MAX_C = 125.0
CAP_DERATE = 0.8
LED_MAX_MA = 20.0
LED_MIN_MA = 1.0
I2C_RISE_MAX_NS = 300.0
I2C_SINK_MAX_MA = 3.0
BUS_CAP_PF = 100.0
GROUND = {"GND", "AGND", "DGND"}
RULES = [
    ("regulator-thermal", "Regulator heat", "power"),
    ("capacitor-derating", "Capacitor voltage margin", "power"),
    ("led-current", "LED current", "power"),
    ("i2c-pullup", "I2C pull-up timing", "signal"),
    ("decoupling", "Decoupling", "signal"),
]

_MULT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1.0, "R": 1.0, "k": 1e3, "K": 1e3, "M": 1e6}


def quantity(text: str) -> float | None:
    """'4k7' -> 4700, '100nF' -> 1e-7, '10uF 16V' -> 1e-5."""
    head = text.strip().split()[0] if text.strip() else ""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([pnuµmRkKM]?)(\d*)(?:F|H|Ω|ohm)?", head)
    if not m:
        return None
    whole, unit, frac = m.groups()
    number = float(f"{whole}.{frac}") if frac and "." not in whole else float(whole)
    return number * _MULT[unit]


def number(text: str | None) -> float | None:
    m = re.match(r"\s*(\d+(?:\.\d+)?)", text or "")
    return float(m.group(1)) if m else None


def rail_volts(net: str) -> float | None:
    """Rail voltage from the net name: +3V3, +5V, +12V."""
    m = re.fullmatch(r"\+(\d+)V(\d*)", net)
    return float(f"{m[1]}.{m[2] or 0}") if m else None


def _pins_of(design: dict) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for net, pins in design["nets"].items():
        for p in pins:
            out.setdefault(p["ref"], {})[p["function"] or p["pin"]] = net
    return out


def _finding(rule: str, ref: str, severity: str, title: str, detail: str, measured: dict, net: str = "") -> dict:
    return {"id": f"{rule}:{ref}:{net}" if net else f"{rule}:{ref}", "rule": rule, "ref": ref, "net": net,
            "severity": severity, "title": title, "detail": detail, "measured": measured}


def check(design: dict) -> list[dict]:
    parts, nets = design["parts"], design["nets"]
    pins = _pins_of(design)
    found: list[dict] = []
    for ref, part in parts.items():
        fields, mine = part["fields"], pins.get(ref, {})
        kind = ref.rstrip("0123456789")
        if kind == "U" and "ThetaJA" in fields:
            vin, vout = rail_volts(mine.get("VIN", "")), rail_volts(mine.get("VOUT", ""))
            amps, theta = number(fields.get("LoadCurrentA")), number(fields.get("ThetaJA"))
            if None not in (vin, vout, amps, theta):
                watts = (vin - vout) * amps
                tj = AMBIENT_C + watts * theta
                if tj > TJ_MAX_C:
                    found.append(_finding(
                        "regulator-thermal", ref, "error", f"{ref} overheats",
                        f"{ref} drops {vin:g} V to {vout:g} V at {amps:g} A: {watts:.2f} W, junction {tj:.0f} °C "
                        f"at {AMBIENT_C:.0f} °C ambient (limit {TJ_MAX_C:.0f} °C).",
                        {"watts": round(watts, 2), "junction_c": round(tj), "limit_c": TJ_MAX_C}))
        if kind == "C":
            rating = number(fields.get("VoltageRating"))
            rail = max((v for n in mine.values() if (v := rail_volts(n)) is not None), default=None)
            if rating and rail and rail > rating * CAP_DERATE:
                found.append(_finding(
                    "capacitor-derating", ref, "error", f"{ref} voltage rating too low",
                    f"{ref} is rated {rating:g} V on a {rail:g} V rail. The rail must stay under "
                    f"{CAP_DERATE:.0%} of rating ({rating * CAP_DERATE:.1f} V).",
                    {"rail_v": rail, "rating_v": rating, "max_rail_v": round(rating * CAP_DERATE, 1)}))
        if kind == "R":
            ohms = quantity(part["value"])
            if not ohms or len(mine) != 2:
                continue
            a, b = mine.values()
            for signal_net, other in ((a, b), (b, a)):
                led = next((p["ref"] for p in nets[signal_net] if p["ref"].startswith("D")), None)
                supply = rail_volts(other)
                vf = number(parts[led]["fields"].get("Vf")) if led else None
                if supply and vf:
                    ma = (supply - vf) / ohms * 1000
                    if not LED_MIN_MA <= ma <= LED_MAX_MA:
                        found.append(_finding(
                            "led-current", ref, "error", f"{led} current out of range",
                            f"{ref} ({part['value']}) from {supply:g} V gives {ma:.1f} mA through {led}; "
                            f"allowed {LED_MIN_MA:g} to {LED_MAX_MA:g} mA.",
                            {"current_ma": round(ma, 1), "max_ma": LED_MAX_MA, "min_ma": LED_MIN_MA}))
    found += _i2c(design, pins)
    found += _decoupling(design)
    return sorted(found, key=lambda f: (f["severity"] != "error", f["id"]))


def _i2c(design: dict, pins: dict) -> list[dict]:
    found = []
    for net in design["nets"]:
        if not re.search(r"(^|_)(SDA|SCL)$", net):
            continue
        pull = None
        for p in design["nets"][net]:
            if p["ref"].startswith("R"):
                other = next((n for n in pins[p["ref"]].values() if n != net), "")
                if rail_volts(other):
                    pull = (p["ref"], quantity(design["parts"][p["ref"]]["value"]), rail_volts(other))
        if pull is None or not pull[1]:
            found.append(_finding("i2c-pullup", net, "error", f"{net} has no pull-up",
                                  f"{net} is open-drain and has no resistor to a supply rail.", {}, net))
            continue
        ref, ohms, volts = pull
        rise_ns = 0.8473 * ohms * BUS_CAP_PF * 1e-12 * 1e9
        sink_ma = (volts - 0.4) / ohms * 1000
        if rise_ns > I2C_RISE_MAX_NS or sink_ma > I2C_SINK_MAX_MA:
            found.append(_finding(
                "i2c-pullup", ref, "error", f"{net} pull-up out of range",
                f"{ref} on {net}: rise time {rise_ns:.0f} ns (max {I2C_RISE_MAX_NS:.0f} ns at 400 kHz, "
                f"{BUS_CAP_PF:.0f} pF bus), sink current {sink_ma:.1f} mA (max {I2C_SINK_MAX_MA:g} mA).",
                {"rise_ns": round(rise_ns), "sink_ma": round(sink_ma, 1)}, net))
    return found


def _decoupling(design: dict) -> list[dict]:
    parts, nets = design["parts"], design["nets"]
    grounded = {p["ref"] for n, ps in nets.items() if n in GROUND for p in ps}
    found = []
    for net, ps in nets.items():
        if rail_volts(net) is None:
            continue
        has_cap = any(p["ref"].startswith("C") and p["ref"] in grounded
                      and 47e-9 <= (quantity(parts[p["ref"]]["value"]) or 0) <= 220e-9 for p in ps)
        for p in ps:
            if p["ref"].startswith("U") and p["function"] in ("VDD", "VCC") and not has_cap:
                found.append(_finding("decoupling", p["ref"], "error", f"{p['ref']} has no decoupling capacitor",
                                      f"{p['ref']} pin {p['function']} on {net} has no 47 to 220 nF capacitor "
                                      "to ground on that rail.", {}, net))
    return found


def apply_change(design: dict, change: dict) -> dict:
    """A change is {action: set_value|set_field|add_decoupling, ref, value, field?, net?}."""
    out = copy.deepcopy(design)
    action, ref = change.get("action"), str(change.get("ref", ""))
    value = str(change.get("value", ""))[:40]
    if action == "add_decoupling":
        net = str(change.get("net", ""))
        if net not in out["nets"] or "GND" not in out["nets"]:
            raise ValueError("unknown net")
        n = 1
        while f"C{n}" in out["parts"]:
            n += 1
        out["parts"][f"C{n}"] = {"value": value, "footprint": "Capacitor_SMD:C_0402",
                                 "fields": {"VoltageRating": "16V"}}
        out["nets"][net].append({"ref": f"C{n}", "pin": "1", "function": ""})
        out["nets"]["GND"].append({"ref": f"C{n}", "pin": "2", "function": ""})
        return out
    if ref not in out["parts"]:
        raise ValueError(f"unknown part {ref}")
    if action == "set_value":
        if quantity(value) is None:
            raise ValueError("value is not a component value")
        out["parts"][ref]["value"] = value
    elif action == "set_field":
        field = change.get("field")
        # Load current is a requirement of the design, so no proposal may edit it.
        if field not in ("VoltageRating", "ThetaJA"):
            raise ValueError("only the voltage rating or package thermal resistance may change")
        if number(value) is None:
            raise ValueError("value is not a number")
        out["parts"][ref]["fields"][field] = value
    else:
        raise ValueError("unknown action")
    return out


def verify(design: dict, finding_id: str, change: dict) -> tuple[bool, str]:
    """A change passes only if the finding clears and no new finding appears."""
    before = {f["id"] for f in check(design)}
    try:
        after = {f["id"] for f in check(apply_change(design, change))}
    except ValueError as e:
        return False, str(e)
    if finding_id in after:
        return False, "the finding is still there after this change"
    if new := after - before:
        return False, "it creates a new finding: " + ", ".join(sorted(new))
    return True, "all checks re-run: the finding clears and nothing new appears"
