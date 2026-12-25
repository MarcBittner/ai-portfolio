"""Common data model: every console's record becomes the same handful of fields."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

PLACEHOLDER_SERIALS = {"", "TO BE FILLED BY O.E.M.", "DEFAULT STRING", "SYSTEM SERIAL NUMBER", "NONE", "0", "UNKNOWN"}

# canonical field -> the name each console uses for it
FIELD_NAMES = {
    "harrier": {
        "id": "device_id",
        "hostname": "hostname",
        "hw_id": "serial_number",
        "machine_guid": "machine_guid",
        "mac": "adapter_mac",
        "last_seen": "last_seen",
    },
    "otter": {
        "id": "uuid",
        "hostname": "computerName",
        "hw_id": "biosSerial",
        "machine_guid": "machineId",
        "last_seen": "lastActive",
    },
    "cobalt": {
        "id": "udid",
        "hostname": "DeviceName",
        "hw_id": "SerialNumber",
        "mac": "WiFiMAC",
        "owner": "EnrolledUser",
        "last_seen": "LastCheckIn",
    },
    "ferry": {
        "id": "objectId",
        "hostname": "displayName",
        "machine_guid": "hwid",
        "owner": "registeredOwner",
        "role": "deviceCategory",
    },
    "cloud": {"id": "instanceId", "hostname": "nameTag", "hw_id": "instanceId", "owner": "ownerTag"},
    "dhcp": {
        "id": "leaseId",
        "hostname": "clientName",
        "mac": "clientMac",
        "ip": "address",
        "start": "granted",
        "end": "ended",
    },
}
SOURCE_LABELS = {
    "harrier": "Harrier EDR",
    "otter": "Otter XDR",
    "cobalt": "Cobalt MDM",
    "ferry": "Ferry Identity",
    "cloud": "Cloud inventory",
    "dhcp": "DHCP log",
}


@dataclass
class Record:
    source: str
    id: str
    hostname: str | None = None
    hw_id: str | None = None
    machine_guid: str | None = None
    mac: str | None = None
    owner: str | None = None
    role: str | None = None
    ip: str | None = None
    start: datetime | None = None
    end: datetime | None = None
    last_seen: datetime | None = None
    raw: dict = field(default_factory=dict)


def _hw_id(value: str) -> str | None:
    value = value.strip().upper()
    return None if value in PLACEHOLDER_SERIALS else value


def _mac(value: str) -> str:
    digits = re.sub(r"[^0-9a-f]", "", value.lower())
    return ":".join(digits[i : i + 2] for i in range(0, 12, 2))


def _time(value: str | int) -> datetime:
    if isinstance(value, int):
        return datetime.fromtimestamp(value, UTC)
    return datetime.fromisoformat(value).astimezone(UTC)


CLEAN = {"hw_id": _hw_id, "mac": _mac, "machine_guid": str.lower, "start": _time, "end": _time, "last_seen": _time}


def from_console(source: str, raw: dict) -> Record:
    fields = {}
    for name, raw_name in FIELD_NAMES[source].items():
        value = raw.get(raw_name)
        if value is not None:
            fields[name] = CLEAN.get(name, lambda v: v)(value)
    # An otter agent on a cloud machine reports the instance it runs on; that beats a placeholder BIOS serial.
    if source == "otter" and raw.get("cloudInstance"):
        fields["hw_id"] = _hw_id(raw["cloudInstance"])
    return Record(source=source, raw=raw, **fields)
