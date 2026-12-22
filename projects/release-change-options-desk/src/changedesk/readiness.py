"""Go or not ready, one release at a time."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Readiness(BaseModel):
    release: str = Field(max_length=10)
    acceptance_owner: str = Field("", max_length=80)
    launch_owner: str = Field("", max_length=80)
    support_owner: str = Field("", max_length=80)
    tests_passed_pct: float = Field(0, ge=0, le=100)
    open_critical_defects: int = Field(0, ge=0, le=10_000)
    integration_test_passed: bool = False
    rollback_rehearsed: bool = False


def check(r: Readiness) -> dict:
    missing = []
    if not r.acceptance_owner.strip():
        missing.append("No one owns acceptance.")
    if not r.launch_owner.strip():
        missing.append("No one owns the launch decision.")
    if not r.support_owner.strip():
        missing.append("No one owns issues after launch.")
    if r.tests_passed_pct < 95:
        missing.append(f"Tests passed is {r.tests_passed_pct:g}%, below the 95% bar.")
    if r.open_critical_defects:
        missing.append(f"Critical defects still open: {r.open_critical_defects}.")
    if not r.integration_test_passed:
        missing.append("The integration test with the client's systems has not passed.")
    if not r.rollback_rehearsed:
        missing.append("Rollback has not been rehearsed.")
    return {"release": r.release, "ready": not missing, "missing": missing}
