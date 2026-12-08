"""Reads a backup and restore runbook as plain text and extracts what it actually commits to.
Pure regex and arithmetic: the same text always gives the same claims."""
from __future__ import annotations

import re

from .catalog import TIERS

_NUM = r"(\d+(?:\.\d+)?)"


def _hours(text: str, label: str) -> float | None:
    m = re.search(label + r"[^.\n]{0,40}?" + _NUM + r"\s*(minutes?|min|hours?|hrs?|h|days?|d)\b", text, re.I)
    if not m:
        return None
    n, u = float(m.group(1)), m.group(2).lower()
    return n / 60 if u.startswith("min") else n * 24 if u.startswith("d") else n


def parse(text: str) -> dict:
    t = text.lower()
    freq = None
    if re.search(r"\bhourly\b|every hour", t):
        freq = 1.0
    elif m := re.search(r"every\s+" + _NUM + r"\s*(hours?|h)\b", t):
        freq = float(m.group(1))
    elif re.search(r"\bdaily\b|nightly|every night|once a day", t):
        freq = 24.0
    ret = None
    if m := re.search(r"retain\w*[^.\n]{0,30}?" + _NUM + r"\s*(days?|d)\b", t) or re.search(_NUM + r"[- ]day retention", t):
        ret = float(m.group(1))
    elif m := re.search(r"retain\w*[^.\n]{0,30}?" + _NUM + r"\s*(years?|y)\b", t):
        ret = float(m.group(1)) * 365
    test = None
    if m := re.search(r"restore[^.\n]{0,30}?test\w*[^.\n]{0,30}?every\s+" + _NUM + r"\s*(days?|d)\b", t):
        test = float(m.group(1))
    elif re.search(r"restore[^.\n]{0,30}?test\w*[^.\n]{0,20}?(quarterly)", t):
        test = 90.0
    elif re.search(r"restore[^.\n]{0,30}?test\w*[^.\n]{0,20}?(annual|yearly|once a year)", t):
        test = 365.0
    elif re.search(r"restore[^.\n]{0,30}?test\w*[^.\n]{0,20}?(monthly)", t):
        test = 30.0
    neg_imm = re.search(r"\b(not|no|without)\b[^.\n]{0,12}immutab", t)
    return {
        "rpo_h": freq,
        "rto_h": _hours(t, r"\b(?:rto|restore (?:time|within)|recover\w* (?:time|within))"),
        "retention_d": ret,
        "immutable": bool(re.search(r"immutab|worm|object lock", t)) and not neg_imm,
        "offsite": bool(re.search(r"off-?site|second region|secondary region|replicat\w* to|cloud copy", t)),
        "restore_test_days": test,
        "isolated_recovery": bool(re.search(r"isolated (recovery|environment)|clean room|air-?gap", t)),
        "sovereign_region": bool(re.search(r"in-?country|eu region|sovereign|stays in (the )?(region|country)", t)),
        "steps": len([ln for ln in text.splitlines() if re.match(r"\s*(\d+[.)]|-|\*)\s+\S", ln)]),
    }


def _meets(claims: dict, tier: dict) -> list[str]:
    gaps = []
    if claims["rpo_h"] is None or claims["rpo_h"] > tier["rpo_h"]:
        gaps.append(f"backup frequency: runbook says {_fmt(claims['rpo_h'])}, {tier['name']} needs every {tier['rpo_h']} h or better")
    if claims["rto_h"] is None or claims["rto_h"] > tier["rto_h"]:
        gaps.append(f"restore time: runbook says {_fmt(claims['rto_h'])}, {tier['name']} needs {tier['rto_h']} h or better")
    if claims["retention_d"] is None or claims["retention_d"] < tier["retention_d"]:
        gaps.append(f"retention: runbook says {_fmt(claims['retention_d'], 'days')}, {tier['name']} needs {tier['retention_d']} days")
    if tier["immutable"] and not claims["immutable"]:
        gaps.append("immutable copy is not described")
    if tier["offsite"] and not claims["offsite"]:
        gaps.append("no off-site or second-region copy is described")
    if claims["restore_test_days"] is None or claims["restore_test_days"] > tier["restore_test_days"]:
        gaps.append(f"restore testing: runbook says {_fmt(claims['restore_test_days'], 'days')}, {tier['name']} needs every {tier['restore_test_days']} days")
    if tier["isolated_recovery"] and not claims["isolated_recovery"]:
        gaps.append("no isolated recovery environment is described")
    return gaps


def _fmt(v, unit="h") -> str:
    return "not stated" if v is None else f"{v:g} {unit}"


def classify(claims: dict) -> dict:
    """Highest tier whose every requirement the runbook meets; the gaps to the next tier up are listed."""
    met = None
    for tier in TIERS:
        if not _meets(claims, tier):
            met = tier
    nxt = TIERS[0] if met is None else (TIERS[TIERS.index(met) + 1] if met is not TIERS[-1] else None)
    return {"tier": met["name"] if met else None,
            "next_tier": nxt["name"] if nxt else None,
            "gaps_to_next": _meets(claims, nxt) if nxt else []}
