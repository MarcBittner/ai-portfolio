"""Sourcing (who to ask) and simulated interviews."""

import hashlib
import random
import re

from .data import CLEAR, SEGMENTS, VAGUE, Respondent, build_pool


def source_panel(n: int, seed: int = 11, vagueness: float | None = None) -> list[Respondent]:
    """Quota sample: proportional to the population mix, largest-remainder rounding."""
    pool = build_pool()
    rng = random.Random(seed)
    raw = {s: share * n for s, share in SEGMENTS.items()}
    quota = {s: int(v) for s, v in raw.items()}
    for s in sorted(raw, key=lambda k: raw[k] - quota[k], reverse=True)[: n - sum(quota.values())]:
        quota[s] += 1
    panel: list[Respondent] = []
    for seg, q in quota.items():
        cands = [r for r in pool if r.segment == seg]
        rng.shuffle(cands)
        panel.extend(cands[:q])
    if vagueness is not None:
        flags = random.Random(seed + 1)
        panel = [Respondent(**{**r.__dict__, "vague": flags.random() < vagueness}) for r in panel]
    return sorted(panel, key=lambda r: r.id)


def _pick(options: list[str], key: str) -> str:
    return options[int(hashlib.sha256(key.encode()).hexdigest(), 16) % len(options)]


def intent_at(price: float, wtp: float) -> int:
    ratio = price / wtp
    for limit, score in ((0.7, 5), (0.9, 4), (1.1, 3), (1.4, 2)):
        if ratio <= limit:
            return score
    return 1


def interview(r: Respondent, price: float) -> dict:
    """Template-written, persona-grounded answers. Deterministic: same input, same transcript."""
    stated_max = round(r.wtp * (0.85 + (int(hashlib.sha256(r.id.encode()).hexdigest(), 16) % 30) / 100))
    habit = _pick([
        "Mostly I order in or cook something simple.", "I plan on Sundays and still end up improvising.",
        "Whatever is fast; takeaway twice a week.", "I cook, but it is a grind after work.",
    ], r.id + "h")
    reaction = f"At ${price:.0f} a month my reaction is a {intent_at(price, r.wtp)} out of 5."
    driver = _pick(VAGUE, r.id + "v") if r.vague else _pick(CLEAR[r.theme], r.id + "c")
    cap = _pick([f"Up to ${stated_max}.", f"Around {stated_max} bucks, no more.",
                 f"I would stop at ${stated_max}."], r.id + "m")
    return {
        "id": r.id, "segment": r.segment, "age": r.age, "income": r.income,
        "intent": intent_at(price, r.wtp),
        "answers": [habit, reaction, f"{cap} {driver}"],
        "driver_text": driver,
        "stated_max": stated_max,
    }


def extract_max_price(text: str) -> float | None:
    m = re.search(r"\$\s?(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*bucks", text)
    if not m:
        return None
    return float(m.group(1) or m.group(2))
