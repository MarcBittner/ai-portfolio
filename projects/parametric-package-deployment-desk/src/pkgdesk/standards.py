import re

import yaml

OPS = {">": lambda a, b: a > b, "<": lambda a, b: a < b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
FIELDS = {"kw", "amps", "drop_pct", "sets", "breaker_a", "load_pct"}

RAW = {
    "hyperscaler": """name: Hyperscaler template
phase: dc
voltage_v: 800
max_drop_pct: 2.0
continuous_factor: 1.25
derate: 0.88
max_parallel: 3
conductor_protected_by_breaker: true
tag_pattern: '^PB\\d-[A-Z]{2}-[A-Z]\\d{2}(-[AB])?$'
sheet_prefix: HS2
rules:
  - {name: Feeder over 400 kW must be split, field: kw, op: '>', value: 400, severity: block}
  - {name: Conductor loaded over 90 percent, field: load_pct, op: '>', value: 90, severity: warn}
""",
    "epc": """name: EPC template
phase: ac3
voltage_v: 480
power_factor: 0.95
max_drop_pct: 3.0
continuous_factor: 1.25
derate: 0.82
max_parallel: 4
conductor_protected_by_breaker: true
tag_pattern: '^[A-Z]{3}-\\d{3}-[A-Z]{2}\\d{2}(-[AB])?$'
sheet_prefix: EP7
rules:
  - {name: Feeder over 600 kW must be split, field: kw, op: '>', value: 600, severity: block}
""",
    "developer": """name: Developer template
phase: dc
voltage_v: 380
max_drop_pct: 1.5
continuous_factor: 1.25
derate: 0.8
max_parallel: 4
conductor_protected_by_breaker: false
tag_pattern: '^[A-Z]\\d-[A-Z]{3}-\\d{2}(-[AB])?$'
sheet_prefix: DV3
rules:
  - {name: Drop above 0.6 percent, field: drop_pct, op: '>', value: 0.6, severity: warn}
""",
}


def parse(text: str) -> dict:
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ValueError(f"not valid YAML: {str(e).splitlines()[0]}") from None
    if not isinstance(d, dict):
        raise ValueError("standards must be a YAML mapping")
    out = {
        "name": str(d.get("name", "Custom template")),
        "phase": d.get("phase"),
        "voltage_v": d.get("voltage_v"),
        "power_factor": d.get("power_factor", 1.0),
        "max_drop_pct": d.get("max_drop_pct"),
        "continuous_factor": d.get("continuous_factor", 1.25),
        "derate": d.get("derate", 1.0),
        "max_parallel": d.get("max_parallel", 1),
        "conductor_protected_by_breaker": bool(d.get("conductor_protected_by_breaker", True)),
        "tag_pattern": d.get("tag_pattern"),
        "sheet_prefix": str(d.get("sheet_prefix", "XX")),
        "rules": d.get("rules") or [],
    }
    rng = {"voltage_v": (50, 2000), "power_factor": (0.5, 1.0), "max_drop_pct": (0.5, 10), "continuous_factor": (1, 2),
           "derate": (0.5, 1.0), "max_parallel": (1, 6)}
    if out["phase"] not in ("dc", "ac3"):
        raise ValueError("phase must be dc or ac3")
    for k, (lo, hi) in rng.items():
        v = out[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(f"{k} must be a number from {lo} to {hi}")
    try:
        re.compile(str(out["tag_pattern"]))
    except re.error:
        raise ValueError("tag_pattern is not a valid regular expression") from None
    if not isinstance(out["rules"], list):
        raise ValueError("rules must be a list")
    for r in out["rules"]:
        ok = isinstance(r, dict) and r.get("field") in FIELDS and r.get("op") in OPS \
            and isinstance(r.get("value"), (int, float)) and r.get("severity") in ("warn", "block")
        if not ok:
            raise ValueError(f"rule needs name, field in {sorted(FIELDS)}, op, numeric value, severity warn|block")
    return out
