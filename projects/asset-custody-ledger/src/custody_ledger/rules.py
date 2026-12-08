"""Deterministic intake checks. These own the verdicts that must never depend on a model."""

from __future__ import annotations

import re
from typing import Any

from . import data

FLAGS: dict[str, tuple[str, str]] = {
    "kyc_not_verified": ("block", "Account identity check is not complete"),
    "serial_duplicate": ("block", "Serial already exists in the vault"),
    "weight_out_of_tolerance": ("hold", "Measured weight outside the product tolerance"),
    "fineness_mismatch": ("hold", "Measured fineness differs from the product standard"),
    "serial_format": ("hold", "Serial does not match the product's format"),
    "value_implausible": ("warn", "Declared value far from the reference value"),
    "text_serial_mismatch": ("hold", "Serial in the notes differs from the serial field"),
    "text_weight_mismatch": ("hold", "Weight in the notes does not fit the product"),
    "text_grade_mismatch": ("hold", "Grade in the notes differs from the grade field"),
    "text_alteration": ("hold", "Notes describe an alteration or repair"),
    "text_provenance_gap": ("hold", "Notes describe a gap in provenance or paperwork"),
    "text_pressure": ("hold", "Notes ask to skip or hurry the checks"),
}
BLOCKING = {k for k, v in FLAGS.items() if v[0] == "block"}


def flag(code: str, detail: str, evidence: list[str], source: str = "rules") -> dict[str, Any]:
    sev, title = FLAGS[code]
    return {"code": code, "severity": sev, "title": title, "detail": detail,
            "evidence": evidence, "source": source}


def check(i: dict[str, Any], kyc: str, vault_serials: set[str]) -> list[dict[str, Any]]:
    spec = data.SPECS[i["sku"]]
    out: list[dict[str, Any]] = []
    if kyc != "verified":
        out.append(flag("kyc_not_verified", f"account identity status is '{kyc}'", [f"kyc={kyc}"]))
    if i["serial"] in vault_serials:
        out.append(flag("serial_duplicate", f"serial {i['serial']} is already held in the vault",
                        [f"serial={i['serial']}"]))
    elif not re.fullmatch(spec["serial_re"], i["serial"] or ""):
        out.append(flag("serial_format", f"serial '{i['serial']}' is not {spec['serial_hint']}",
                        [f"serial={i['serial']}"]))
    diff = i["weight_g"] - spec["weight_g"]
    if abs(diff) > spec["tol_g"]:
        out.append(flag("weight_out_of_tolerance",
                        f"measured {i['weight_g']} g vs {spec['weight_g']} g +/- {spec['tol_g']} g "
                        f"({abs(diff):.1f} g {'under' if diff < 0 else 'over'})",
                        [f"scale={i['weight_g']} g"]))
    if spec["fineness"] and i.get("fineness") is not None and abs(i["fineness"] - spec["fineness"]) > 0.0005:
        out.append(flag("fineness_mismatch", f"measured {i['fineness']} vs standard {spec['fineness']}",
                        [f"xrf={i['fineness']}"]))
    exp = _expected_value(i, spec)
    if exp and not exp[0] <= i["value_usd"] <= exp[1]:
        out.append(flag("value_implausible",
                        f"declared ${i['value_usd']:,} vs reference range ${exp[0]:,.0f} to ${exp[1]:,.0f}",
                        [f"declared={i['value_usd']}"]))
    return out


def _expected_value(i: dict[str, Any], spec: dict[str, Any]) -> tuple[float, float] | None:
    if spec["fineness"]:
        mid = i["weight_g"] * (i.get("fineness") or spec["fineness"]) * data.PRICE_PER_G_GOLD
        return mid * 0.8, mid * 1.2
    return spec.get("value_range")
