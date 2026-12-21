"""Customer standards documents (plain text) and the extractor that turns them into engine configuration."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

REDUNDANCY = ("N", "N+1", "N+2", "2N")

CUSTOMERS: dict[str, dict] = {
    "hyperscale": {
        "name": "Northfield Compute (hyperscale hall)",
        "project": "NFC1",
        "standards": """Design ambient: 38 C
Racks: 480
Rack density: 12 kW
Cooling redundancy: N+1
Power redundancy: 2N
Design margin: 15 %
Cooling unit: 350 kW
UPS module: 500 kW
Document number: HS-{project}-{disc}-{seq:03d}
Layer scheme: HS-{disc}-{system}
PM system: tracker (fields: ref, title, owner, due, severity)
""",
        "layer_map": {"E-POWER": "HS-ELEC-POWER", "M-HVAC": "HS-MECH-COOLING", "A-RACK": "HS-ARCH-RACK"},
        "bim": {"cooling_units": 22, "ups_modules": 26, "layers": ["E-POWER", "M-HVAC", "A-RACK", "E-POWR-TEMP"]},
        "pm_fields": ["ref", "title", "owner", "due", "severity"],
        "doc_pattern": r"^HS-NFC1-[A-Z]{1,4}-\d{3}$",
    },
    "epc": {
        "name": "Brightline Constructors (EPC, colocation build)",
        "project": "BLC7",
        "standards": """Design ambient: 35 C
Racks: 220
Rack density: 8 kW
Cooling redundancy: N+2
Power redundancy: N+1
Design margin: 10 %
Cooling unit: 250 kW
UPS module: 400 kW
Document number: BLC-{project}-{disc}-{seq:04d}
Layer scheme: BLC_{disc}_{system}
PM system: issue log (fields: id, subject, assignee, needed_by, priority)
""",
        "layer_map": {"E-POWER": "BLC_E_PWR", "M-HVAC": "BLC_M_CLG", "A-RACK": "BLC_A_RK"},
        "bim": {"cooling_units": 10, "ups_modules": 6, "layers": ["E-POWER", "M-HVAC", "A-RACK"]},
        "pm_fields": ["id", "subject", "assignee", "needed_by", "priority"],
        "doc_pattern": r"^BLC-BLC7-[A-Z]{1,4}-\d{4}$",
    },
    "developer": {
        "name": "Harbor Edge Developers (edge sites)",
        "project": "HED3",
        "standards": """Design ambient: 41 C
Racks: 60
Rack density: 6 kW
Cooling redundancy: N+1
Power redundancy: 2N+1
Design margin: 10 %
Cooling unit: 100 kW
UPS module: 120 kW
Document number: HED-{project}-{disc}-{seq:03d}
Layer scheme: HED-{disc}-{system}
PM system: tracker (fields: ref, title, owner, due, severity)
""",
        "layer_map": {"E-POWER": "HED-E-PWR", "M-HVAC": "HED-M-CLG", "A-RACK": "HED-A-RK"},
        "bim": {"cooling_units": 6, "ups_modules": 8, "layers": ["E-POWER", "M-HVAC", "A-RACK", "M-HVAC-OLD"]},
        "pm_fields": ["ref", "title", "owner", "due", "severity"],
        "doc_pattern": r"^HED-HED3-[A-Z]{1,4}-\d{3}$",
    },
}

_RULES: list[tuple[str, str, object]] = [
    (r"design ambient:\s*(\d+(?:\.\d+)?)\s*c", "ambient_c", float),
    (r"racks:\s*(\d+)", "racks", int),
    (r"rack density:\s*(\d+(?:\.\d+)?)\s*kw", "kw_per_rack", float),
    (r"cooling redundancy:\s*(\S+)", "cooling_redundancy", str),
    (r"power redundancy:\s*(\S+)", "power_redundancy", str),
    (r"design margin:\s*(\d+(?:\.\d+)?)\s*%", "margin_pct", float),
    (r"cooling unit:\s*(\d+)\s*kw", "cooling_unit_kw", float),
    (r"ups module:\s*(\d+)\s*kw", "ups_module_kw", float),
    (r"document number:\s*(\S+)", "doc_template", str),
    (r"layer scheme:\s*(\S+)", "layer_scheme", str),
    (r"pm system:\s*(.+)", "pm_system", str),
]


@dataclass
class Extracted:
    config: dict = field(default_factory=dict)
    gaps: list[dict] = field(default_factory=list)


def extract(text: str) -> Extracted:
    """Rule-based extractor (no language model). Every line is either understood or reported as a gap."""
    out = Extracted()
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        for pat, key, cast in _RULES:
            m = re.fullmatch(pat, line, flags=re.I)
            if m:
                out.config[key] = cast(m.group(1)) if cast is not str else m.group(1).strip()
                break
        else:
            out.gaps.append({"line": n, "text": line, "reason": "no rule for this line"})
    for key in ("cooling_redundancy", "power_redundancy"):
        val = out.config.get(key)
        if val is not None and val not in REDUNDANCY:
            out.gaps.append(
                {"line": None, "text": f"{key}: {val}", "reason": f"engine supports {', '.join(REDUNDANCY)}; '{val}' is not modelled"}
            )
    return out
