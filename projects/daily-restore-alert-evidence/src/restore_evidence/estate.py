"""One service standard, inherited by every managed environment; a client states only what differs."""

from __future__ import annotations

from dataclasses import dataclass

STANDARD = {"rpo_hours": 24, "rto_minutes": 120, "alert_minutes": 10}


@dataclass(frozen=True)
class Environment:
    key: str
    name: str
    about: str
    cloud: str
    size_gb: int
    rows: int
    overrides: dict

    @property
    def targets(self) -> dict:
        return {**STANDARD, **self.overrides}


ENVIRONMENTS = (
    Environment("benefits", "Benefits portal", "public claims intake", "AWS GovCloud", 180, 900, {}),
    Environment("casework", "Case management", "agency case records", "AWS GovCloud", 420, 1400, {"rpo_hours": 4}),
    Environment("grants", "Grants ledger", "payments and awards", "Azure Government", 95, 700, {"rto_minutes": 60}),
    Environment("records", "Records archive", "document retention", "AWS GovCloud", 260, 1100, {"alert_minutes": 15}),
)
BY_KEY = {e.key: e for e in ENVIRONMENTS}
