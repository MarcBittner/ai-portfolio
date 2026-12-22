"""Made-up requirements baseline for a wireless e-stop product feature."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Requirement:
    id: str
    feature: str
    path: str  # happy | unhappy | safety | security | regulatory
    domains: tuple[str, ...]
    params: tuple[str, ...]
    text: str


R = Requirement
REQUIREMENTS = (
    R("SYS-001", "stop", "happy", ("hardware", "firmware"), ("processing_ms",),
      "When the operator presses stop, the receiver shall open the stop output within 100 ms of receiving the frame."),
    R("SYS-002", "stop", "unhappy", ("firmware",), ("heartbeat_ms", "missed_limit", "processing_ms"),
      "If no valid frame arrives, the receiver shall stop the machine within 500 ms of the last valid frame."),
    R("SYS-003", "stop", "safety", ("firmware", "safety"), (),
      "The receiver shall power on in the stopped state and stay stopped until a valid reset is received."),
    R("SYS-004", "stop", "safety", ("firmware", "safety"), ("reset_needs_release",),
      "The receiver shall ignore a reset while the stop button is still pressed."),
    R("SYS-005", "stop", "security", ("firmware", "security"), ("verify_mac",),
      "The receiver shall reject any frame whose message authentication code does not verify with the paired key."),
    R("SYS-006", "stop", "security", ("firmware", "security"), (),
      "The receiver shall reject any frame whose sequence number is not greater than the last accepted one."),
    R("SYS-007", "stop", "unhappy", ("hardware", "firmware"), ("low_battery_pct",),
      "When controller battery is at or below 15 %, the system shall raise a low-battery warning."),
    R("SYS-008", "stop", "regulatory", ("hardware", "safety"), (),
      "The stop button shall be red on a yellow background and latch mechanically, per ISO 13850."),
    R("SYS-009", "remote control", "happy", ("firmware", "cloud"), (),
      "The controller shall send drive commands to the machine quickly and handle errors appropriately."),
    R("SYS-010", "remote control", "happy", ("cloud",), (),
      "The cloud service shall record every stop event with device id, reason and time within 5 s of receipt."),
)
