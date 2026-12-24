import pytest

from stimconsole import sealed
from stimconsole.device import PULSES, SHIFT_AT, Device, Refused


def run(device, seconds):
    for _ in range(int(seconds / 0.2)):
        device.tick(0.2)


def realign(device):
    for name in ["back"] * 3 + ["up"] * 2 + ["level"] * 2:
        device.command(name)


def test_head_shift_pauses_and_stops_pulses():
    device = Device()
    device.command("start")
    run(device, 30)
    assert device.state == "paused" and device.pauses == 1
    assert device.pulses == SHIFT_AT


def test_resume_refused_until_back_on_target():
    device = Device()
    device.command("start")
    run(device, 30)
    with pytest.raises(Refused):
        device.command("resume")
    assert device.guidance().startswith("Move the coil")
    realign(device)
    assert device.guidance() == "Coil is on target"
    device.command("resume")
    run(device, 30)
    assert device.state == "completed" and device.pulses == PULSES
    assert device.record()["outcome"] == "completed"


def test_cannot_start_off_target():
    device = Device()
    device.command("shift")
    with pytest.raises(Refused):
        device.command("start")


def test_tilt_alone_trips_the_interlock():
    device = Device()
    device.command("start")
    device.move(0, 0, 12)
    device.tick(0.2)
    assert device.state == "paused" and device.pulses == 0


def test_sealed_record_rejects_change_and_wrong_context():
    nonce, ciphertext = sealed.seal({"pulses": 600}, "ws:1")
    assert b"pulses" not in ciphertext
    assert sealed.unseal(nonce, ciphertext, "ws:1") == {"pulses": 600}
    assert sealed.unseal(nonce, ciphertext, "ws:2") is None
    assert sealed.unseal(nonce, bytes([ciphertext[0] ^ 1]) + ciphertext[1:], "ws:1") is None
