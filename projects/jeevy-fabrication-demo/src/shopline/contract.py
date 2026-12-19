from __future__ import annotations

from datetime import datetime

CFH_TO_LPM = 0.471947

V1_FIELDS = {"seq", "ts", "joint_id", "pass_no", "amps", "volts", "wfs", "travel", "gas_lpm"}
V2_FIELDS = (V1_FIELDS - {"gas_lpm"}) | {"gas_cfh"}
RANGES = {
    "amps": (0.0, 600.0), "volts": (0.0, 60.0), "wfs": (0.0, 400.0),
    "travel": (0.2, 30.0), "gas_lpm": (0.0, 60.0),
}
ADAPTER_GAS = "gas_cfh_to_lpm"


class Reject(Exception):
    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code, self.reason = code, reason


def validate(sample: dict, schema_version: int, adapters: list[str]) -> dict:
    if schema_version == 1:
        allowed = V1_FIELDS
    elif schema_version == 2:
        if ADAPTER_GAS not in adapters:
            raise Reject(
                "schema_unregistered",
                "schema_version 2 is not registered: it sends gas_cfh (cubic feet per hour) where "
                "contract v1 expects gas_lpm (litres per minute)",
            )
        allowed = V2_FIELDS
    else:
        raise Reject("schema_unregistered", f"schema_version {schema_version} is not registered")
    extra = sorted(set(sample) - allowed)
    if extra:
        raise Reject("unknown_field", f"field {extra[0]!r} is not in contract v{schema_version}")
    missing = sorted(allowed - set(sample))
    if missing:
        raise Reject("missing_field", f"required field {missing[0]!r} is missing")
    row = dict(sample)
    try:
        row["seq"] = int(row["seq"])
        row["pass_no"] = int(row["pass_no"])
        row["ts"] = datetime.fromisoformat(str(row["ts"]))
        row["joint_id"] = str(row["joint_id"])
        for k in ("amps", "volts", "wfs", "travel", "gas_lpm", "gas_cfh"):
            if k in row:
                row[k] = float(row[k])
    except (TypeError, ValueError) as e:
        raise Reject("bad_type", f"a field has the wrong type: {e}") from e
    if schema_version == 2:
        row["gas_lpm"] = round(row.pop("gas_cfh") * CFH_TO_LPM, 4)
    if row["seq"] < 0 or not 1 <= row["pass_no"] <= 9:
        raise Reject("out_of_range", "seq or pass_no is outside its range")
    for k, (lo, hi) in RANGES.items():
        if not lo <= row[k] <= hi:
            raise Reject("out_of_range", f"{k}={row[k]:g} is outside the physical range {lo:g} to {hi:g}")
    row["schema_version"] = schema_version
    return row
