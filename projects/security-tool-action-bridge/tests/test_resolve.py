from datetime import UTC, datetime

from action_bridge.records import Record, from_console
from action_bridge.resolve import find, resolve


def rec(source, rid, **fields):
    return Record(source=source, id=rid, **fields)


def groups(devices):
    return sorted(sorted(r.id for r in d.records) for d in devices)


def test_same_hostname_never_joins_two_serials():
    devices = resolve([rec("edr", "a", hostname="LT-1", hw_id="S1"), rec("edr", "b", hostname="LT-1", hw_id="S2")])
    assert groups(devices) == [["a"], ["b"]]
    assert len(find(devices, {"host": "lt-1"})) == 2


def test_same_hostname_does_not_join_even_without_a_serial():
    devices = resolve([rec("edr", "a", hostname="LT-1", hw_id="S1"), rec("idp", "b", hostname="LT-1")])
    assert groups(devices) == [["a"], ["b"]]


def test_records_join_through_a_chain_of_strong_keys():
    devices = resolve(
        [
            rec("edr", "a", hw_id="S1", machine_guid="g1"),
            rec("mdm", "b", hw_id="S1", mac="aa"),
            rec("idp", "c", machine_guid="g1"),
            rec("dhcp", "d", mac="aa"),
        ]
    )
    assert groups(devices) == [["a", "b", "c", "d"]]


def test_machine_guid_from_a_cloned_image_is_not_used():
    devices = resolve([rec("edr", "a", hw_id="S1", machine_guid="g"), rec("edr", "b", hw_id="S2", machine_guid="g")])
    assert groups(devices) == [["a"], ["b"]]
    assert "machine_guid" in devices[0].ignored


def test_chain_that_ends_in_two_serials_is_a_conflict():
    devices = resolve(
        [
            rec("edr", "a", hw_id="S1", machine_guid="g"),
            rec("mdm", "b", hw_id="S2", mac="m"),
            rec("idp", "c", machine_guid="g", mac="m"),
        ]
    )
    assert len(devices) == 1
    assert devices[0].conflict


def test_each_console_dialect_becomes_the_same_fields():
    edr = from_console(
        "harrier",
        {
            "device_id": "h",
            "hostname": "LT-1",
            "serial_number": "PF1",
            "machine_guid": "AB-1",
            "adapter_mac": "00-50-B6-00-00-01",
            "last_seen": "2026-12-21T10:17:00+01:00",
        },
    )
    mdm = from_console(
        "cobalt",
        {
            "udid": "u",
            "DeviceName": "LT-1",
            "SerialNumber": " pf1 ",
            "WiFiMAC": "0050.b600.0001",
            "EnrolledUser": "x",
            "LastCheckIn": 1797844620,
        },
    )
    assert edr.hw_id == mdm.hw_id == "PF1"
    assert edr.mac == mdm.mac == "00:50:b6:00:00:01"
    assert edr.last_seen == mdm.last_seen == datetime(2026, 12, 21, 9, 17, tzinfo=UTC)


def test_factory_placeholder_is_not_a_serial():
    vm = from_console(
        "otter",
        {
            "uuid": "o",
            "computerName": "B",
            "biosSerial": "To Be Filled By O.E.M.",
            "machineId": "g",
            "lastActive": "2026-12-21T09:00:00Z",
        },
    )
    assert vm.hw_id is None
