"""An invented sensor board with planted faults, written in KiCad netlist form."""

from __future__ import annotations

PARTS = {
    "U1": ("LDO-3V3", "Package_TO:SOT-223", {"ThetaJA": "90", "LoadCurrentA": "0.25"}),
    "U2": ("MCU-32", "Package_QFP:LQFP-32", {}),
    "U3": ("TEMP-SENSOR", "Package_SON:SON-6", {}),
    "C1": ("10uF", "Capacitor_SMD:C_0805", {"VoltageRating": "10V"}),
    "C2": ("10uF", "Capacitor_SMD:C_0805", {"VoltageRating": "16V"}),
    "C3": ("100nF", "Capacitor_SMD:C_0402", {"VoltageRating": "16V"}),
    "R1": ("47k", "Resistor_SMD:R_0402", {}),
    "R2": ("2k2", "Resistor_SMD:R_0402", {}),
    "R3": ("47", "Resistor_SMD:R_0402", {}),
    "D1": ("LED green", "LED_SMD:LED_0603", {"Vf": "2.1"}),
}
NETS = {
    "+12V": [("U1", "1", "VIN"), ("C1", "1", "")],
    "+3V3": [("U1", "3", "VOUT"), ("C2", "1", ""), ("U2", "1", "VDD"), ("C3", "1", ""),
             ("R1", "1", ""), ("R2", "1", ""), ("R3", "1", "")],
    "+1V8": [("U3", "1", "VDD")],
    "I2C_SDA": [("U2", "20", "SDA"), ("U3", "3", "SDA"), ("R1", "2", "")],
    "I2C_SCL": [("U2", "21", "SCL"), ("U3", "4", "SCL"), ("R2", "2", "")],
    "LED_A": [("R3", "2", ""), ("D1", "2", "A")],
    "GND": [("U1", "2", "GND"), ("C1", "2", ""), ("C2", "2", ""), ("C3", "2", ""), ("U2", "2", "GND"),
            ("U3", "2", "GND"), ("D1", "1", "K")],
}


def netlist(parts: dict = PARTS, nets: dict = NETS) -> str:
    out = ['(export (version "E")', "  (components"]
    for ref, (value, footprint, fields) in parts.items():
        out.append(f'    (comp (ref "{ref}") (value "{value}") (footprint "{footprint}")')
        if fields:
            body = " ".join(f'(field (name "{k}") "{v}")' for k, v in fields.items())
            out.append(f"      (fields {body})")
        out[-1] += ")"
    out += ["  )", "  (nets"]
    for code, (name, pins) in enumerate(nets.items(), 1):
        out.append(f'    (net (code "{code}") (name "{name}")')
        for ref, pin, function in pins:
            extra = f' (pinfunction "{function}")' if function else ""
            out.append(f'      (node (ref "{ref}") (pin "{pin}"){extra})')
        out[-1] += ")"
    out += ["  ))", ""]
    return "\n".join(out)
