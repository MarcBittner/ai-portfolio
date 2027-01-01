"""Thirty made-up support jobs, the same on both sides at the start."""

from datetime import date, timedelta

from .mapping import PRIORITIES, STATUSES

TITLES = (
    "Badge reader at the north door rejects cards", "Label printer in dispatch prints blank labels",
    "Night backup ends with a warning", "New starter needs a laptop by Monday",
    "Warehouse scanner loses its network", "Meeting room screen stays black",
    "Shared drive is almost full", "Password reset mail arrives late",
    "Loading bay camera shows the wrong time", "Payroll export fails on one record",
    "Guest network drops every hour", "Desk phone rings but has no sound",
    "Door intercom cannot call reception", "Server room is warmer than usual",
    "Timesheet page loads very slowly", "Replace the cracked tablet screen",
    "Order form rejects a valid postcode", "Fire panel test is due",
    "Forklift terminal asks for a licence", "Invoice scans arrive upside down",
    "Remote access times out at lunch", "Keyboard tray broken at desk 14",
    "Stock count app shows yesterday", "Add a second monitor for planning",
    "Mail rule sends alerts to nobody", "Battery swap for the alarm unit",
    "Old printer queue still appears", "Visitor sign-in kiosk frozen",
    "Temperature log has a gap", "Update the map on the entrance screen",
)


def jobs() -> list[dict]:
    start = date(2027, 1, 11)
    return [
        {
            "key": f"OT-{101 + n}",
            "ref": f"SUP-{1 + n}",
            "title": title,
            "priority": PRIORITIES[(n + 2) % 4],
            "status": STATUSES[(n + 1) % 3],
            "due": (start + timedelta(days=n)).isoformat(),
        }
        for n, title in enumerate(TITLES)
    ]
