"""Pure platform rules: data classes, redaction, model routing and budgets."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

CLASSES = ("internal", "resident_pii", "phi")
NAMES = ("Dana Whitlock", "Margaret Doyle")

_RESTRICTED = re.compile(r"\b[A-Z]\d{2}\.\d{1,2}\b|\bdiagnos\w*|\bdementia\b|\binsulin\b|\bmedications?\b|\bdiabet\w*|\bMRN\b", re.I)
_PII = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\b\d{3}-\d{3}-\d{4}\b|\bR-\d{3}\b|" + "|".join(NAMES), re.I)
_REDACT = (
    (re.compile(r"\b[A-Z]\d{2}\.\d{1,2}\b"), "[code]"),
    (re.compile(r"\binsulin glargine \d+ units", re.I), "[drug]"),
    (re.compile(r"\bdiabetes\b", re.I), "[condition]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.\w+"), "[email]"),
    (re.compile(r"\b\d{3}-\d{3}-\d{4}\b"), "[phone]"),
    (re.compile("|".join(NAMES)), "[resident]"),
)


def classify(text: str) -> str:
    if _RESTRICTED.search(text):
        return "phi"
    return "resident_pii" if _PII.search(text) else "internal"


def highest(*classes: str) -> str:
    return max(classes, key=CLASSES.index)


def redact(text: str) -> str:
    for pattern, token in _REDACT:
        text = pattern.sub(token, text)
    return text


@dataclass(frozen=True)
class Lane:
    provider: str
    usd_per_1k: float
    latency_ms: int


LANES = {
    "frontier": Lane("hosted provider A", 0.0120, 1400),
    "fast": Lane("hosted provider B", 0.0012, 450),
    "in-house": Lane("own GPUs", 0.0030, 900),
}


@dataclass(frozen=True)
class Policy:
    allowed: dict = field(default_factory=lambda: {
        "internal": ("fast", "frontier", "in-house"),
        "resident_pii": ("frontier", "in-house"),
        "phi": ("in-house",),
    })
    scores: dict = field(default_factory=lambda: {
        "ci_triage": {"fast": 0.90, "frontier": 0.96, "in-house": 0.86},
        "care_support": {"fast": 0.78, "frontier": 0.95, "in-house": 0.88},
        "code_review": {"fast": 0.74, "frontier": 0.94, "in-house": 0.79},
    })
    floors: dict = field(default_factory=lambda: {"ci_triage": 0.85, "care_support": 0.85, "code_review": 0.90})


@dataclass(frozen=True)
class Route:
    lane: str | None
    why: str
    skipped: tuple


def route(policy: Policy, task: str, data_class: str, down: frozenset = frozenset()) -> Route:
    """Cheapest lane that may see this data, clears the task's eval floor and is up. None means fail closed."""
    skipped, eligible = [], []
    for name in LANES:
        score, floor = policy.scores[task][name], policy.floors[task]
        if name not in policy.allowed[data_class]:
            skipped.append((name, f"may not see {data_class} data"))
        elif score < floor:
            skipped.append((name, f"eval score {score:.2f} under floor {floor:.2f}"))
        elif name in down:
            skipped.append((name, "provider is down"))
        else:
            eligible.append(name)
    if not eligible:
        return Route(None, "no lane may take this request, so it fails closed", tuple(skipped))
    best = min(eligible, key=lambda n: LANES[n].usd_per_1k)
    return Route(best, f"cheapest lane allowed for {data_class} data that clears the {task} floor", tuple(skipped))


def cost(lane: str, *texts: str) -> float:
    return round(sum(len(t) for t in texts) / 4 / 1000 * LANES[lane].usd_per_1k, 6)


def within_budget(spent: float, budget: float) -> bool:
    return spent < budget
