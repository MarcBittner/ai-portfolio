"""Fraud signals for a signup. Every signal names its weight and the evidence; the decision is the sum, never a model's say-so."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

DISPOSABLE = {"mailinator.com", "tempmail.io", "guerrillamail.com", "10minutemail.net", "yopmail.com", "trashmail.org"}
MINING = re.compile(r"\b(crypto ?mining|miner|mining pool|xmrig|ethash|kawpow|hashrate|hash rate|monero|nicehash)\b", re.I)
RESALE = re.compile(r"\b(resell|re-sell|reseller|sublease|rent out|white[- ]label (?:gpu|compute)|resale)\b", re.I)
CATEGORIES = ("inference_serving", "fine_tuning", "batch_embedding", "crypto_mining", "resale", "unclear")
HOLD_AT, REJECT_AT = 30, 60
NEW_ACCOUNT_GPU_CAP = 8


@dataclass
class Application:
    email: str
    company: str
    use_case: str
    card_country: str
    ip_country: str
    prepaid_card: bool = False
    accounts_on_card: int = 1
    gpus_requested: int = 1
    gpu_hours_prepay_usd: float = 0.0
    evidence_site: bool = True


@dataclass
class Signal:
    name: str
    weight: int
    evidence: str
    source: str = "rule"


@dataclass
class Review:
    signals: list[Signal] = field(default_factory=list)
    score: int = 0
    decision: str = "approve"
    reasons: list[str] = field(default_factory=list)


def rule_signals(a: Application) -> list[Signal]:
    out: list[Signal] = []
    domain = a.email.rsplit("@", 1)[-1].lower()
    if domain in DISPOSABLE:
        out.append(Signal("disposable_email", 25, f"{domain} is a throwaway mailbox provider"))
    if a.card_country.upper() != a.ip_country.upper():
        out.append(Signal("country_mismatch", 20, f"card issued in {a.card_country.upper()}, signup from {a.ip_country.upper()}"))
    if a.prepaid_card:
        out.append(Signal("prepaid_card", 15, "payment is a prepaid card"))
    if a.accounts_on_card >= 3:
        out.append(Signal("card_reuse", 30, f"the same card is on {a.accounts_on_card} accounts"))
    if a.gpus_requested > NEW_ACCOUNT_GPU_CAP:
        out.append(Signal("gpu_burst", 20, f"{a.gpus_requested} GPUs asked on day one; new accounts start at {NEW_ACCOUNT_GPU_CAP}"))
    if not a.evidence_site:
        out.append(Signal("no_web_presence", 10, "no company site or repository given"))
    m = MINING.search(a.use_case)
    if m:
        out.append(Signal("mining_text", 40, f'use case says "{m.group(0)}"'))
    r = RESALE.search(a.use_case)
    if r:
        out.append(Signal("resale_text", 25, f'use case says "{r.group(0)}"'))
    return out


CORROBORATE = {
    "crypto_mining": re.compile(r"hash|proof|chain|token|coin|wallet|nonce|validator|rig|pool|full load|24/7", re.I),
    "resale": re.compile(r"resell|rent|lease|clients?|customers?|agenc|brand|spare|capacity|white", re.I),
}


def model_signal(a: Application, category: str, quote: str) -> Signal | None:
    """A model category counts only if its short quote is really in the text, is not the whole text, and
    contains a word that independently fits the category: a small model will otherwise flag anything."""
    q = quote.strip()
    if category not in CORROBORATE or not 8 <= len(q) <= 90 or len(q.split()) > 12 or q.lower() not in a.use_case.lower():
        return None
    if len(q) > 0.8 * len(a.use_case.strip()) or not CORROBORATE[category].search(q):
        return None
    name = "mining_text" if category == "crypto_mining" else "resale_text"
    if any(s.name == name for s in rule_signals(a)):
        return None
    return Signal(f"model_{name}", 30 if category == "crypto_mining" else 20, f'model flagged {category} citing "{q}"', "model")


def decide(signals: list[Signal]) -> Review:
    score = sum(s.weight for s in signals)
    names = {s.name for s in signals}
    reasons: list[str] = []
    decision = "approve" if score < HOLD_AT else "hold" if score < REJECT_AT else "reject"
    if names & {"mining_text", "model_mining_text"} and decision == "approve":
        decision = "hold"
        reasons.append("mining language always goes to a person")
    if "model_mining_text" in names and decision == "reject" and score - 30 < REJECT_AT:
        decision = "hold"
        reasons.append("a model-only signal cannot reject on its own")
    return Review(signals, score, decision, reasons)


def review(a: Application, extra: Signal | None = None) -> Review:
    sig = rule_signals(a)
    if extra:
        sig.append(extra)
    return decide(sig)


def quota(decision: str, gpus_requested: int) -> dict:
    if decision == "approve":
        g = min(gpus_requested, NEW_ACCOUNT_GPU_CAP)
        return {"tier": "standard", "gpus": g, "spend_cap_usd": g * 900, "prepay_required": False}
    if decision == "hold":
        return {"tier": "trial", "gpus": 1, "spend_cap_usd": 25, "prepay_required": True}
    return {"tier": "none", "gpus": 0, "spend_cap_usd": 0, "prepay_required": True}


def tenant_id(company: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")[:30] or "tenant"
