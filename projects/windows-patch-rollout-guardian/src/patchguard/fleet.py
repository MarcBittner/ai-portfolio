"""Synthetic Windows fleet: what the management console reports vs what the endpoint agent sees."""

import sqlite3
from dataclasses import dataclass

TARGET_BUILD = "26100.3194"
OLD_BUILD = "26100.2894"
RELEASE_KB = "KB5051987"
CHROME_TARGET = "131.0.6778.205"
CHROME_OLD = "129.0.6668.101"
STALE_HOURS = 72

ERRORS = {
    "0x800f0922": "update could not finish on the system partition (low free space)",
    "0x80070643": "recovery partition too small for the update package",
    "0x800f081f": "component store is missing source files",
}


@dataclass
class Device:
    id: str
    ring: int
    group: str
    intune_state: str
    intune_checkin_hours: int
    build: str
    agent_seen_hours: int
    uptime_days: int
    reboot_pending: bool
    bitlocker_on: bool
    free_gb: int
    chrome: str
    error: str | None


def _mk(i: int) -> Device:
    ring = 0 if i < 8 else 1 if i < 24 else 2 if i < 60 else 3
    groups = ["engineering", "sales", "support", "finance", "executive"]
    d = Device(
        id=f"WS-{i + 1:04d}", ring=ring, group=groups[(i * 3) % 5], intune_state="compliant",
        intune_checkin_hours=2 + i % 9, build=TARGET_BUILD if ring < 3 else OLD_BUILD,
        agent_seen_hours=1 + i % 6, uptime_days=1 + i % 9, reboot_pending=False, bitlocker_on=True,
        free_gb=40 + (i * 7) % 160, chrome=CHROME_TARGET if i % 7 else CHROME_OLD, error=None,
    )
    if i in (10,):
        d.error, d.build, d.free_gb = "0x800f0922", OLD_BUILD, 4
    if 24 <= i <= 28:
        d.error, d.build, d.free_gb = "0x800f0922", OLD_BUILD, 2 + i % 4
        if i <= 27:
            d.intune_state = "failed"
    elif 29 <= i <= 32:
        d.error, d.build = "0x80070643", OLD_BUILD
    elif 33 <= i <= 34:
        d.error, d.build = "0x800f081f", OLD_BUILD
    elif 41 <= i <= 44:
        d.build, d.reboot_pending, d.uptime_days = OLD_BUILD, True, 19 + i % 5
    elif 47 <= i <= 49:
        d.build, d.agent_seen_hours = OLD_BUILD, 120 + (i - 47) * 90
    if i in (20, 21):
        d.build, d.agent_seen_hours = OLD_BUILD, 200 + i
    if i in (55, 62):
        d.bitlocker_on = False
    return d


def build_fleet() -> list[Device]:
    return [_mk(i) for i in range(72)]


def build_key(b: str) -> tuple[int, ...]:
    return tuple(int(x) for x in b.split("."))


def at_target(d: Device) -> bool:
    return build_key(d.build) >= build_key(TARGET_BUILD)


def to_sqlite(fleet: list[Device]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(
        """
        CREATE TABLE hosts(host TEXT, ring INTEGER, owner_group TEXT, agent_last_seen_hours INTEGER, intune_state TEXT);
        CREATE TABLE os_version(host TEXT, name TEXT, build TEXT);
        CREATE TABLE patches(host TEXT, hotfix_id TEXT, installed_on TEXT);
        CREATE TABLE bitlocker_info(host TEXT, drive_letter TEXT, protection_status INTEGER);
        CREATE TABLE uptime(host TEXT, days INTEGER);
        CREATE TABLE logical_drives(host TEXT, device_id TEXT, free_gb INTEGER);
        CREATE TABLE programs(host TEXT, name TEXT, version TEXT);
        """
    )
    for d in fleet:
        db.execute("INSERT INTO hosts VALUES(?,?,?,?,?)", (d.id, d.ring, d.group, d.agent_seen_hours, d.intune_state))
        db.execute("INSERT INTO os_version VALUES(?,?,?)", (d.id, "Windows 11 Enterprise", d.build))
        if at_target(d):
            db.execute("INSERT INTO patches VALUES(?,?,?)", (d.id, RELEASE_KB, "2026-11-24"))
        db.execute("INSERT INTO bitlocker_info VALUES(?,?,?)", (d.id, "C:", int(d.bitlocker_on)))
        db.execute("INSERT INTO uptime VALUES(?,?)", (d.id, d.uptime_days))
        db.execute("INSERT INTO logical_drives VALUES(?,?,?)", (d.id, "C:", d.free_gb))
        db.execute("INSERT INTO programs VALUES(?,?,?)", (d.id, "Google Chrome", d.chrome))
    db.commit()
    return db
