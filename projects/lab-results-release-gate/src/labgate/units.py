"""Spellings are brought to their UCUM code; the unit library does the converting."""

from __future__ import annotations

from functools import cache

from ucumvert import PintUcumRegistry

# The two micro characters look alike and are different: U+00B5 and U+03BC.
SPELLINGS = {
    "nM": "nmol/L",
    "nmol/L": "nmol/L",
    "uM": "umol/L",
    "\u00b5M": "umol/L",
    "\u03bcM": "umol/L",
    "umol/L": "umol/L",
    "ug/mL": "ug/mL",
}


@cache
def _registry() -> PintUcumRegistry:
    return PintUcumRegistry()


def ucum(spelling: str) -> str | None:
    return SPELLINGS.get(spelling.strip())


@cache
def _molar_factor(code: str) -> float | None:
    registry = _registry()
    unit = registry.from_ucum(code)
    molar = registry.from_ucum("mol/L")
    if unit.dimensionality != molar.dimensionality:
        return None  # a weight per volume needs the molecular weight, which the file does not carry
    return unit.to(molar.units).magnitude


def is_amount(code: str) -> bool:
    return _molar_factor(code) is not None


def to_molar(value: float, code: str) -> float:
    factor = _molar_factor(code)
    if factor is None:
        raise ValueError(f"{code} is not an amount of substance per volume")
    return value * factor
