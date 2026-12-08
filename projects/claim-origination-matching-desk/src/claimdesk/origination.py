"""Origination: notice text -> extracted fields -> authorities -> scored verdict. Pure code."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date

from .data import AS_OF, AUTHORITIES

STATES = {"CA", "NY", "TX", "FL", "GA", "WA", "OR", "IL", "NJ", "MA", "CT", "OH", "PA"}
DATA_LEXICON = {
    "ssn": ("social security",),
    "health": ("health", "medical", "appointment", "patient record"),
    "financial": ("card number", "bank account", "payment card"),
    "name": ("full name", "name,", "name and", ", name"),
    "email": ("email address",),
    "address": ("home address",),
}
SENSITIVE = {"ssn", "health", "financial"}
KIND_WORDS = {
    "breach": ("unauthorized party", "breach", "accessed"),
    "privacy": ("tracking pixel", "pixel", "session-replay", "recordings", "shared"),
    "antitrust": ("agreed", "competitors", "overcharge", "coordinated"),
}
PER_PERSON = {"breach": 100, "privacy": 250}
SETTLEMENT_RATE = 0.05


@dataclass
class Fields:
    kind: str
    discovered: str | None
    count: int | None
    states: list[str]
    data_types: list[str]
    encrypted: bool | None
    keys_taken: bool
    arbitration: bool
    no_consent: bool | None
    overcharge_pct: float | None
    spend: int | None


@dataclass
class Factor:
    label: str
    points: int
    authority: str | None = None


@dataclass
class Case:
    fields: Fields
    authorities: list[str]
    factors: list[Factor]
    score: int
    verdict: str
    reason: str
    estimate_usd: int | None
    exposure_usd: int | None
    missing: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _kind(t: str) -> str:
    hits = {k: sum(w in t for w in ws) for k, ws in KIND_WORDS.items()}
    best = max(hits, key=lambda k: hits[k])
    if hits[best] == 0:
        return "unknown"
    if best == "breach" and hits["privacy"] > hits["breach"] and "tracking" in t:
        return "privacy"
    return best


def extract(text: str) -> Fields:
    t = text.lower()
    d = re.search(r"\d{4}-\d{2}-\d{2}", text)
    c = re.search(r"([\d,]{3,})\s+(?:residents|customers|users|consumers|patients|members|"
                  r"people|subscribers|readers|purchasers)", text)
    pct = re.search(r"(\d+(?:\.\d+)?)%\s+overcharge", t)
    spend = re.search(r"average annual spend of \$([\d,]+)", t)
    types = [k for k, ws in DATA_LEXICON.items() if any(w in t for w in ws)]
    if "email address only" in t:
        types = ["email"]
    enc = None
    if re.search(r"unencrypted|plaintext|not encrypted", t):
        enc = False
    elif "encrypted" in t:
        enc = True
    no_consent = None
    if "without consent" in t:
        no_consent = True
    elif "accepted the consent" in t:
        no_consent = False
    return Fields(
        kind=_kind(t),
        discovered=d.group(0) if d else None,
        count=int(c.group(1).replace(",", "")) if c else None,
        states=sorted(s for s in STATES if re.search(rf"\b{s}\b", text)),
        data_types=types,
        encrypted=enc,
        keys_taken="keys were also taken" in t,
        arbitration="mandatory arbitration" in t,
        no_consent=no_consent,
        overcharge_pct=float(pct.group(1)) if pct else None,
        spend=int(spend.group(1).replace(",", "")) if spend else None,
    )


def _age_years(discovered: str) -> float:
    return (date.fromisoformat(AS_OF) - date.fromisoformat(discovered)).days / 365.25


def assess(f: Fields) -> Case:
    factors: list[Factor] = []
    cites: list[str] = []
    missing: list[str] = []

    def done(verdict: str, reason: str, est: int | None = None, exp: int | None = None) -> Case:
        return Case(f, sorted(set(cites)), factors, sum(x.points for x in factors), verdict,
                    reason, est, exp, missing)

    if f.kind == "unknown":
        return done("decline", "Not a claimable event: no breach, tracking or price-fixing facts.")
    if f.discovered and _age_years(f.discovered) > 3:
        cites.append("A6")
        return done("decline", "Older than three years from discovery; the limitation period has run.")
    if f.kind == "breach" and f.data_types and not set(f.data_types) & SENSITIVE:
        cites.append("A7")
        return done("decline", "Only low-sensitivity data was exposed; no concrete harm.")
    if f.kind == "privacy" and f.no_consent is False and not set(f.data_types) & SENSITIVE:
        cites.append("A3")
        return done("decline", "Visitors consented and nothing sensitive was shared.")

    if f.kind in ("breach", "privacy") and f.count is None:
        missing.append("number of affected people")
    if f.kind == "antitrust":
        if f.overcharge_pct is None:
            missing.append("overcharge size")
        if f.count is None:
            missing.append("number of purchasers")
        if f.spend is None and f.overcharge_pct is not None:
            missing.append("average annual spend")
    if missing:
        return done("needs_info", "Cannot size the case: missing " + ", ".join(missing) + ".")

    if f.kind == "breach":
        cites.append("A1")
        sens = set(f.data_types) & SENSITIVE
        if sens:
            factors.append(Factor("sensitive data exposed: " + ", ".join(sorted(sens)), 2))
        if f.encrypted is False or f.keys_taken:
            factors.append(Factor("data readable by the intruder", 2, "A2"))
            cites.append("A2")
        elif f.encrypted:
            factors.append(Factor("data was encrypted", -2, "A2"))
        if len(f.states) >= 3:
            factors.append(Factor("three or more states", 1))
    elif f.kind == "privacy":
        cites.append("A3")
        if set(f.data_types) & SENSITIVE:
            factors.append(Factor("sensitive categories shared", 2, "A3"))
        if f.no_consent:
            factors.append(Factor("shared without consent", 2, "A3"))
    else:
        cites.append("A4")
        pct = f.overcharge_pct or 0.0
        factors.append(Factor(f"overcharge {pct:g}%", 3 if pct >= 5 else 2 if pct >= 2 else 0, "A4"))

    n = f.count or 0
    factors.append(Factor(f"{n:,} affected", 2 if n >= 10_000 else 1 if n >= 1_000 else -2))
    if f.arbitration:
        cites.append("A5")
        factors.append(Factor("mandatory arbitration clause", -2, "A5"))

    score = sum(x.points for x in factors)
    exposure = estimate = None
    if f.kind in PER_PERSON:
        exposure = n * PER_PERSON[f.kind]
        estimate = int(exposure * SETTLEMENT_RATE)
    elif f.spend and f.overcharge_pct is not None:
        exposure = int(n * f.spend * f.overcharge_pct / 100)
        estimate = exposure
    if score >= 3:
        return done("refer", f"Score {score} clears the referral bar of 3.", estimate, exposure)
    return done("needs_info", f"Score {score} is below the referral bar of 3; a reviewer should "
                              "decide whether to gather more facts.", estimate, exposure)


def run(text: str) -> Case:
    return assess(extract(text))


def authority_text(ids: list[str]) -> dict[str, str]:
    return {i: AUTHORITIES[i] for i in ids}
