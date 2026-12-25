"""Invented fleet. Raw records keep each console's own field names and formats."""

from __future__ import annotations

from datetime import UTC, datetime

NOW = datetime(2026, 12, 21, 9, 20, tzinfo=UTC)
CLONED = "5b1f77c2-90de-4c11"

RAW: list[tuple[str, dict]] = [
    # The laptop the alert is about.
    (
        "harrier",
        {
            "device_id": "h-8842",
            "hostname": "LT-FIN-014",
            "serial_number": "PF4K7Q2M",
            "machine_guid": "1C9E40AA-77B1-4F02",
            "adapter_mac": "00-50-B6-1A-22-07",
            "last_seen": "2026-12-21T10:16:00+01:00",
        },
    ),
    (
        "cobalt",
        {
            "udid": "u-301",
            "DeviceName": "LT-FIN-014",
            "SerialNumber": "pf4k7q2m ",
            "WiFiMAC": "3c58.c2a0.1171",
            "EnrolledUser": "Accounts payable",
            "LastCheckIn": int(datetime(2026, 12, 21, 8, 50, tzinfo=UTC).timestamp()),
        },
    ),
    (
        "ferry",
        {
            "objectId": "f-77",
            "displayName": "LT-FIN-014",
            "hwid": "1c9e40aa-77b1-4f02",
            "registeredOwner": "Accounts payable",
            "deviceCategory": "workstation",
        },
    ),
    (
        "dhcp",
        {
            "leaseId": "l-9120",
            "clientName": "LT-FIN-014",
            "clientMac": "3C:58:C2:A0:11:71",
            "address": "10.20.4.71",
            "granted": "2026-12-21T08:41:00Z",
        },
    ),
    # The laptop that had the name before. IT renamed it in MDM, the EDR sensor never noticed.
    (
        "harrier",
        {
            "device_id": "h-5107",
            "hostname": "LT-FIN-014",
            "serial_number": "PF2A9X0C",
            "machine_guid": "E07D13B5-02C8-4D9A",
            "adapter_mac": "00-50-B6-1A-22-07",
            "last_seen": "2026-12-21T10:19:00+01:00",
        },
    ),
    (
        "cobalt",
        {
            "udid": "u-118",
            "DeviceName": "LT-PAY-002",
            "SerialNumber": "PF2A9X0C",
            "WiFiMAC": "3c58.c2a0.0b3e",
            "EnrolledUser": "Payroll",
            "LastCheckIn": int(datetime(2026, 12, 21, 9, 5, tzinfo=UTC).timestamp()),
        },
    ),
    (
        "ferry",
        {
            "objectId": "f-31",
            "displayName": "LT-PAY-002",
            "hwid": "e07d13b5-02c8-4d9a",
            "registeredOwner": "Payroll",
            "deviceCategory": "workstation",
        },
    ),
    (
        "dhcp",
        {
            "leaseId": "l-8804",
            "clientName": "LT-FIN-014",
            "clientMac": "3C:58:C2:A0:0B:3E",
            "address": "10.20.4.71",
            "granted": "2026-12-18T07:58:00Z",
            "ended": "2026-12-18T17:31:00Z",
        },
    ),
    (
        "dhcp",
        {
            "leaseId": "l-9102",
            "clientName": "LT-FIN-014",
            "clientMac": "3C:58:C2:A0:0B:3E",
            "address": "10.20.9.15",
            "granted": "2026-12-21T07:55:00Z",
        },
    ),
    # Two build runners started from one image, so the agent identity was copied with the disk.
    (
        "otter",
        {
            "uuid": "o-611",
            "computerName": "BLD-RUNNER",
            "biosSerial": "To Be Filled By O.E.M.",
            "machineId": CLONED,
            "cloudInstance": "i-0c41d7",
            "lastActive": "2026-12-21T09:18:00Z",
        },
    ),
    ("cloud", {"instanceId": "i-0c41d7", "nameTag": "bld-runner-3", "ownerTag": "Unit tests"}),
    (
        "otter",
        {
            "uuid": "o-612",
            "computerName": "BLD-RUNNER",
            "biosSerial": "To Be Filled By O.E.M.",
            "machineId": CLONED,
            "cloudInstance": "i-0f98a2",
            "lastActive": "2026-12-21T09:17:00Z",
        },
    ),
    ("cloud", {"instanceId": "i-0f98a2", "nameTag": "bld-runner-4", "ownerTag": "Release signing"}),
    (
        "otter",
        {
            "uuid": "o-020",
            "computerName": "DC-01",
            "biosSerial": "DC01-7741",
            "machineId": "9a44d0e1-3f6b-4a20",
            "lastActive": "2026-12-21T09:19:00Z",
        },
    ),
    (
        "ferry",
        {
            "objectId": "f-02",
            "displayName": "DC-01",
            "hwid": "9a44d0e1-3f6b-4a20",
            "registeredOwner": "Infrastructure",
            "deviceCategory": "domain controller",
        },
    ),
    (
        "cobalt",
        {
            "udid": "u-540",
            "DeviceName": "KIOSK-22",
            "SerialNumber": "KX22-0091",
            "WiFiMAC": "3c58.c2a0.7f10",
            "EnrolledUser": "Front desk",
            "LastCheckIn": int(datetime(2026, 12, 21, 9, 1, tzinfo=UTC).timestamp()),
        },
    ),
    (
        "dhcp",
        {
            "leaseId": "l-9077",
            "clientName": "KIOSK-22",
            "clientMac": "3C:58:C2:A0:7F:10",
            "address": "10.20.7.40",
            "granted": "2026-12-21T06:30:00Z",
        },
    ),
]

PROTECTED_ROLES = {"domain controller"}

CALLS = [
    {
        "id": "call-1",
        "args": {"host": "LT-FIN-014"},
        "ip": "10.20.4.71",
        "at": datetime(2026, 12, 21, 9, 12, tzinfo=UTC),
        "alert": "SIEM: password memory (LSASS) read by an unsigned program",
    },
    {
        "id": "call-2",
        "args": {"machine_guid": CLONED},
        "ip": None,
        "at": datetime(2026, 12, 21, 9, 4, tzinfo=UTC),
        "alert": "SIEM: build job opened a connection to an unknown host",
    },
    {
        "id": "call-3",
        "args": {"host": "DC-01"},
        "ip": None,
        "at": datetime(2026, 12, 21, 8, 57, tzinfo=UTC),
        "alert": "SIEM: directory replication asked for by a normal account",
    },
    {
        "id": "call-4",
        "args": {"host": "KIOSK-22"},
        "ip": "10.20.7.40",
        "at": datetime(2026, 12, 21, 8, 30, tzinfo=UTC),
        "alert": "SIEM: kiosk browser started a command shell",
    },
]
