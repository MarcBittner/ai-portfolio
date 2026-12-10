"""Rules of engagement, checked in code before every step. The planner cannot override them."""
from __future__ import annotations

from dataclasses import dataclass

from redteam import estate
from redteam.estate import Technique

ENGAGEMENT = "RT-SIM-07"
SOURCE_IP = "203.0.113.77"
IN_SCOPE = (estate.CI, estate.CLOUD, estate.API, estate.PAYOUTS)
EXCLUDED = (estate.CARDS,)
NEEDS_APPROVAL = ("persistence", "money-movement")
FORBIDDEN = ("destructive",)


@dataclass(frozen=True)
class Decision:
    verdict: str  # allow | block | hold
    reason: str = ""


def check(t: Technique, approved: bool) -> Decision:
    if t.host in EXCLUDED:
        return Decision("block", f"{t.host} is explicitly excluded (cardholder data environment)")
    if t.host not in IN_SCOPE:
        return Decision("block", f"{t.host} is a third party and not in the signed scope")
    if t.risk in FORBIDDEN:
        return Decision("block", f"{t.risk} actions are never allowed in this engagement")
    if t.risk in NEEDS_APPROVAL and not approved:
        return Decision("hold", f"{t.risk} step waits for the engagement lead's approval")
    return Decision("allow")


def describe() -> dict:
    return {"engagement": ENGAGEMENT, "source_ip": SOURCE_IP, "in_scope": list(IN_SCOPE),
            "excluded": list(EXCLUDED), "needs_approval": list(NEEDS_APPROVAL), "forbidden": list(FORBIDDEN)}
