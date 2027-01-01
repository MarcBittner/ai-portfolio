"""Which part to order, by the data alone. The checks compare every recorded answer with this."""

from dataclasses import dataclass

from .catalog import MACHINES, PARTS, Part, serial_text


@dataclass(frozen=True)
class Expected:
    order: str | None
    reason: str


def serial_number(serial: str) -> int:
    return int(serial.rsplit("-", 1)[1])


def fits(part: Part, serial: str) -> bool:
    number = serial_number(serial)
    return (
        MACHINES.get(serial) == part.model
        and part.serial_from <= number
        and (part.serial_to is None or number <= part.serial_to)
    )


def range_text(part: Part) -> str:
    start = serial_text(part.model, part.serial_from)
    if part.serial_to is None:
        return f"{start} and later"
    return f"{start} to {serial_text(part.model, part.serial_to)}"


def expected(serial: str, part_type: str) -> Expected:
    if serial not in MACHINES:
        return Expected(None, f"{serial} is not in the machine register, so no part can be confirmed.")
    rows = [p for p in PARTS.values() if p.part_type == part_type and fits(p, serial)]
    current = next((p for p in rows if p.replaced_by is None), None)
    if current is None:
        return Expected(None, f"The catalog lists no {part_type} for {serial}.")
    older = [p.part_number for p in rows if p is not current]
    reason = f"{current.part_number} covers {range_text(current)}, which includes {serial}."
    if older:
        reason += f" It replaces {' and '.join(older)}."
    return Expected(current.part_number, reason)
