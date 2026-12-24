"""Does the proof we hold cover the model we want to serve?"""
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil, sqrt

from .schema import Group, Policy, Setup

Z = 1.644854  # one-sided 95%


@dataclass
class Compared:
    name: str
    before: float
    after: float
    change: float
    low: float
    high: float
    margin: float
    verdict: str  # holds | worse | unclear
    cases: int
    more_cases: int | None = None


def wilson(passed: float, total: float, z: float) -> tuple[float, float]:
    p, z2 = passed / total, z * z
    mid = (p + z2 / (2 * total)) / (1 + z2 / total)
    half = z / (1 + z2 / total) * sqrt(p * (1 - p) / total + z2 / (4 * total * total))
    return mid - half, mid + half


def newcombe(x1: float, n1: float, x2: float, n2: float, z: float = Z) -> tuple[float, float]:
    """Range for p1 - p2 from the two Wilson ranges (Newcombe 1998, method 10)."""
    p1, p2 = x1 / n1, x2 / n2
    (l1, u1), (l2, u2) = wilson(x1, n1, z), wilson(x2, n2, z)
    return p1 - p2 - sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), p1 - p2 + sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def compare(before: Group, after: Group, margin: float) -> Compared:
    """Holds only if the worst plausible change stays inside the margin; worse only if the best one is outside it."""
    low, high = (100 * v for v in newcombe(after.passed, after.total, before.passed, before.total))
    b, a = 100 * before.passed / before.total, 100 * after.passed / after.total
    out = Compared(before.name, b, a, a - b, low, high, margin, "unclear", after.total)
    if low >= -margin:
        out.verdict = "holds"
    elif high < -margin:
        out.verdict = "worse"
    elif a - b > -margin:
        out.more_cases = _more_cases(before, after, margin)
    return out


def _more_cases(before: Group, after: Group, margin: float) -> int | None:
    """Cases to add to both sides, if the rates stay as they are."""
    def enough(n: int) -> bool:
        low, _ = newcombe(after.passed / after.total * n, n, before.passed / before.total * n, n)
        return 100 * low >= -margin

    low = 1
    high = max(before.total, after.total)
    while not enough(high):
        low, high = high, high * 2
        if high > 1_000_000:
            return None
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (low, mid) if enough(mid) else (mid, high)
    n = ceil(high / 10) * 10
    return max(n - min(before.total, after.total), 10)


CHANGES = ("model", "precision", "context", "gpu", "cache")


def signed(s: Setup, tier: int, policy: Policy, today: date) -> str:
    if s.signed_on is None or s.signed_on > today:
        return "none"
    return "valid" if today - s.signed_on <= timedelta(policy.signoff_days[tier - 1]) else "expired"


def review_hours(reference: Setup, s: Setup, tier: int, policy: Policy, today: date) -> tuple[int, str]:
    """Hours of independent review before this setup may serve, and what they are for."""
    own = signed(s, tier, policy, today)
    if own == "valid":
        return 0, "signed off"
    ref = signed(reference, tier, policy, today)
    if ref == "none" and own == "none":
        return policy.hours.first[tier - 1], "first review"
    if own == "expired":
        return policy.hours.renewal[tier - 1], "sign-off has expired"
    changed = [c for c in CHANGES if getattr(s, c) != getattr(reference, c)]
    needs = [(getattr(policy.hours, c)[tier - 1], f"review of the new {LABEL[c]}") for c in changed]
    if ref == "expired":
        needs.append((policy.hours.renewal[tier - 1], "sign-off has expired"))
    return max(needs, key=lambda n: n[0]) if needs else (0, "signed off")


LABEL = {"model": "model", "precision": "number format", "context": "context length", "gpu": "GPU type",
         "cache": "prompt cache"}
