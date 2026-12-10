"""Fictional quarter for an enterprise platform that syncs advisor software. All invented."""

import random
from dataclasses import dataclass
from datetime import date, timedelta

from delivery_board import tiers

AS_OF = date(2026, 3, 2)
STAGES = ["spec", "build", "review", "verify", "released"]


@dataclass(frozen=True)
class Milestone:
    key: str
    name: str
    audience: str
    promised: date


@dataclass(frozen=True)
class Change:
    id: str
    title: str
    milestone: str
    author: str  # "agent" or "engineer"
    owner: str
    stage: str
    touches: tuple[str, ...]
    lines: int
    has_tests: bool
    reviewed: int  # tier of review actually done; 0 = none yet
    escaped: bool = False
    days: float = 0.0  # spec to production, released changes only

    @property
    def tier(self) -> int:
        return tiers.required(list(self.touches), self.lines, self.has_tests)[0]

    @property
    def under_reviewed(self) -> bool:
        return self.stage in ("verify", "released") and self.reviewed < self.tier


MILESTONES = [
    Milestone("custodian", "Second custodian sync", "promised to two enterprise customers", date(2026, 3, 16)),
    Milestone("audit", "SOC 2 audit trail export", "auditor fieldwork starts that week", date(2026, 3, 9)),
    Milestone("fees", "Fee schedule editor", "announced by the sales team", date(2026, 3, 20)),
    Milestone("portal", "Onboarding checklist in the portal", "internal date", date(2026, 3, 18)),
]


def _c(i, title, ms, author, owner, stage, touches, lines, tests=True, reviewed=0):
    return Change(f"CH-{i}", title, ms, author, owner, stage, tuple(touches), lines, tests, reviewed)


OPEN = [
    _c(401, "Map the custodian's position file to our account model", "custodian", "agent", "Team Sync", "review", ["integration", "client_data"], 420),
    _c(402, "Retry and replay for failed custodian sync jobs", "custodian", "agent", "Team Sync", "review", ["integration"], 260),
    _c(403, "Backfill 18 months of holdings (schema migration)", "custodian", "engineer", "Team Sync", "build", ["schema", "client_data"], 180),
    _c(404, "Store the custodian access token with rotation", "custodian", "agent", "Team Sync", "review", ["access", "integration"], 140),
    _c(405, "Reconciliation report for mismatched positions", "custodian", "agent", "Team Sync", "spec", ["integration"], 310),
    _c(406, "Signed export of every permission change", "audit", "agent", "Team Platform", "review", ["access", "client_data"], 220),
    _c(407, "Keep audit events for seven years", "audit", "engineer", "Team Platform", "verify", ["schema"], 90, True, 3),
    _c(408, "Download button and filters for auditors", "audit", "agent", "Team Platform", "verify", ["client_data"], 160, True, 2),
    _c(409, "Fee tier editor screen", "fees", "agent", "Team Billing", "build", [], 280),
    _c(410, "Fee calculation for breakpoint schedules", "fees", "agent", "Team Billing", "spec", ["money"], 240),
    _c(411, "Preview of next invoice before saving", "fees", "agent", "Team Billing", "spec", ["money"], 130),
    _c(412, "Checklist component and saved progress", "portal", "agent", "Team Portal", "review", [], 190),
    _c(413, "Email reminder for unfinished steps", "portal", "agent", "Team Portal", "build", [], 80),
    _c(414, "Webhook when onboarding completes", "portal", "agent", "Team Portal", "verify", ["integration"], 110, True, 2),
]

_TITLES = {
    (): ["Tidy table filters", "Copy fix on settings page", "Add empty state to reports", "Speed up search box"],
    ("integration",): ["CRM contact sync field", "Webhook retry limit", "New connector setting"],
    ("money",): ["Rounding on prorated fee", "Invoice line grouping"],
    ("access",): ["Read-only role for support", "Session token expiry"],
    ("schema",): ["Index migration for activity table"],
    ("client_data",): ["Client export adds household name"],
}


def history(seed: int = 7) -> list[Change]:
    """Released changes of the last quarter. Skipped review is planted as the main cause of escapes."""
    rng = random.Random(seed)
    kinds = list(_TITLES)
    out = []
    for i in range(240):
        touches = rng.choices(kinds, weights=[40, 24, 10, 10, 8, 8])[0]
        author = "agent" if rng.random() < 0.68 else "engineer"
        lines = rng.randint(20, 480)
        tests = rng.random() < 0.9
        need = tiers.required(list(touches), lines, tests)[0]
        skipped = need > 1 and rng.random() < (0.16 if author == "agent" else 0.07)
        done = need - 1 if skipped else need
        escaped = rng.random() < (0.22 if skipped else 0.025)
        base = {1: 1.4, 2: 3.2, 3: 5.8}[need] * (0.65 if author == "agent" else 1.0)
        out.append(
            Change(
                f"CH-{100 + i}", rng.choice(_TITLES[touches]), "", author, "", "released",
                touches, lines, tests, done, escaped, round(base * rng.uniform(0.6, 1.5), 1),
            )
        )
    return out


def add_workdays(start: date, n: int) -> date:
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d
