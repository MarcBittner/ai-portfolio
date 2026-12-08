"""Reported (Intune) vs actual (osquery agent) device health."""

from patchguard.fleet import STALE_HOURS, Device, at_target

CLASSES = ("healthy", "not-yet-due", "failed-update", "reboot-stuck", "unverified", "security-drift")


def classify(d: Device, offered: bool) -> str:
    if d.agent_seen_hours > STALE_HOURS:
        return "unverified"
    if d.error:
        return "failed-update"
    if not at_target(d):
        if not offered:
            return "not-yet-due"
        return "reboot-stuck" if d.reboot_pending else "failed-update"
    if not d.bitlocker_on:
        return "security-drift"
    return "healthy"


def reported_ok(d: Device) -> bool:
    return d.intune_state == "compliant"


def actual_ok(cls: str) -> bool:
    return cls in ("healthy", "not-yet-due")


def table(fleet: list[Device], offered: dict[int, bool]) -> list[dict]:
    rows = []
    for d in fleet:
        cls = classify(d, offered.get(d.ring, True))
        rows.append(
            {
                "id": d.id, "ring": d.ring, "group": d.group, "reported": d.intune_state, "build": d.build,
                "agent_seen_hours": d.agent_seen_hours, "error": d.error, "class": cls,
                "gap": reported_ok(d) and not actual_ok(cls),
            }
        )
    return rows
