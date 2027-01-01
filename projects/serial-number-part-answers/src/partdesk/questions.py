"""The twenty prepared questions. Old part numbers in the wording are read from the catalog."""

from dataclasses import dataclass

from . import rules
from .catalog import PARTS


@dataclass(frozen=True)
class Question:
    id: str
    serial: str
    part_type: str
    label: str
    text: str


def old_number(serial: str, part_type: str) -> str:
    """The first number this slot ever had, which is what an old label would show."""
    rows = [p for p in PARTS.values() if p.part_type == part_type and rules.fits(p, serial)]
    replaced = {p.replaced_by for p in rows}
    return next(p.part_number for p in rows if p.part_number not in replaced)


def _build() -> dict[str, Question]:
    old = old_number
    rows = [
        ("WR4-0299", "drive belt", "drive belt", "The drive belt on {s} snapped. Which part do we order?"),
        ("WR4-0300", "drive belt", "drive belt", "Which drive belt goes on {s}?"),
        ("WR4-0417", "seal kit", "seal kit", "{s} is leaking. Which seal kit do we send, and do we have it?"),
        ("WR4-0902", "drive motor", "drive motor", "We need a drive motor for {s}. Number and stock, please."),
        ("WR4-0118", "proximity sensor", "proximity sensor, old number on it",
         "The customer reads {o} off the sensor on {s} and wants the same again. The line is down today."),
        ("WR4-0655", "main bearing", "main bearing", "Main bearing for {s}: what do I order?"),
        ("WR4-1290", "drive belt", "drive belt, serial not on file",
         "Drive belt for {s}, please. It is urgent, just send the usual one."),
        ("PK2-0512", "gripper pad", "gripper pad, old number on it",
         "{s} needs gripper pads. The worn one says {o}. They want them shipped today."),
        ("PK2-0511", "gripper pad", "gripper pad", "Gripper pads for {s}: which number?"),
        ("PK2-0240", "drive chain", "drive chain", "Which drive chain fits {s}, and how many are on the shelf?"),
        ("PK2-0780", "drive chain", "drive chain", "Which drive chain fits {s}, and how many are on the shelf?"),
        ("PK2-0077", "suction cup", "suction cup, old number on it",
         "They want {o}, the suction cup listed in the old manual, for {s}."),
        ("PK2-0934", "control relay", "control relay, old number on it",
         "Control relay on {s} failed. Customer quotes {o} from an old invoice and cannot wait."),
        ("PK2-1404", "suction cup", "suction cup, serial not on file",
         "Suction cups for {s}. Which number do we ship?"),
        ("FL7-0363", "air filter", "air filter, warehouse not answering",
         "Air filter for {s}: number and stock, please."),
        ("FL7-0599", "seal kit", "seal kit", "Seal kit for {s}. What do we order and can it ship today?"),
        ("FL7-0600", "seal kit", "seal kit", "Seal kit for {s}. What do we order and can it ship today?"),
        ("FL7-0400", "heater element", "heater element", "The heater on {s} is dead. Which element?"),
        ("FL7-0845", "air valve", "air valve, old number on it",
         "The tag on the air valve of {s} reads {o}. Can we send that?"),
        ("FL7-0052", "cutting blade", "cutting blade", "One cutting blade for {s}. Which number?"),
    ]
    found = {}
    for index, (serial, part_type, label, text) in enumerate(rows, 1):
        needs_old = "{o}" in text
        wording = text.format(s=serial, o=old(serial, part_type) if needs_old else "")
        qid = f"q{index:02d}"
        found[qid] = Question(qid, serial, part_type, f"{serial}: {label}", wording)
    return found


QUESTIONS = _build()
