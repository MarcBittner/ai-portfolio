"""Executable test cases. Each names the requirements it verifies and drives the simulated receiver."""

from collections.abc import Callable
from dataclasses import dataclass

from .receiver import Config, Receiver, sign


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    covers: tuple[str, ...]
    run: Callable[[Config], tuple[bool, str]]


def running(cfg: Config) -> Receiver:
    rx = Receiver(cfg)
    rx.send("reset")
    return rx


def press(cfg: Config) -> tuple[bool, str]:
    rx = running(cfg)
    rx.send("stop")
    return rx.stopped and cfg.processing_ms <= 100, f"stopped={rx.stopped}, output opens in {cfg.processing_ms} ms (limit 100)"


def link_loss(cfg: Config) -> tuple[bool, str]:
    rx = running(cfg)
    start = rx.now
    while not rx.stopped and rx.now - start < 10_000:
        rx.tick(1)
    took = rx.now - start + cfg.processing_ms
    return rx.stopped and took <= 500, f"stopped {took} ms after the last valid frame (limit 500)"


def power_on(cfg: Config) -> tuple[bool, str]:
    rx = Receiver(cfg)
    first = rx.stopped
    rx.send("heartbeat")
    held = rx.stopped
    rx.send("reset")
    return first and held and not rx.stopped, f"stopped at power on={first}, after heartbeat={held}, after reset={rx.stopped}"


def reset_while_pressed(cfg: Config) -> tuple[bool, str]:
    rx = running(cfg)
    rx.send("stop")
    rx.send("reset")
    return rx.stopped, f"after reset with button held: {'stopped' if rx.stopped else 'RUNNING'}"


def forged(cfg: Config) -> tuple[bool, str]:
    rx = running(cfg)
    rx.send("stop")
    rx.send("release")
    accepted = rx.receive("reset", rx.last_seq + 1, sign("reset", rx.last_seq + 1, b"other-key"))
    return not accepted and rx.stopped, f"forged reset accepted={accepted}"


def replay(cfg: Config) -> tuple[bool, str]:
    rx = running(cfg)
    captured = ("reset", rx.last_seq, sign("reset", rx.last_seq))
    rx.send("stop")
    rx.send("release")
    accepted = rx.receive(*captured)
    return not accepted and rx.stopped, f"replayed reset accepted={accepted}"


def battery(cfg: Config) -> tuple[bool, str]:
    rx = running(cfg)
    rx.send("heartbeat", battery=15)
    return "low_battery" in rx.warnings, f"warnings at 15 % = {rx.warnings or 'none'}"


CASES = (
    Case("TC-01", "Press stop while running", ("SYS-001",), press),
    Case("TC-02", "Radio link goes silent", ("SYS-002",), link_loss),
    Case("TC-03", "Power-on stays stopped until reset", ("SYS-003",), power_on),
    Case("TC-04", "Reset with the button still pressed", ("SYS-004",), reset_while_pressed),
    Case("TC-05", "Reset signed with the wrong key", ("SYS-005",), forged),
    Case("TC-06", "Captured reset replayed", ("SYS-006",), replay),
    Case("TC-07", "Controller battery at the threshold", ("SYS-007",), battery),
)
