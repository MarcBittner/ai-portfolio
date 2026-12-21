"""Minimal HL7 v2 reader for ADT^A01 (admit) and ORU^R01 (result) messages."""
from __future__ import annotations

from dataclasses import dataclass


class Hl7Error(ValueError):
    pass


@dataclass(frozen=True)
class Record:
    control_id: str
    kind: str
    mrn: str
    family: str
    given: str
    event_time: str
    code: str
    value: str
    unit: str


def _field(seg: list[str], i: int) -> str:
    return seg[i] if i < len(seg) else ""


def parse(raw: str) -> Record:
    segs = {}
    for line in raw.replace("\r\n", "\r").replace("\n", "\r").split("\r"):
        if line:
            parts = line.split("|")
            segs.setdefault(parts[0], parts)
    msh, pid = segs.get("MSH"), segs.get("PID")
    if msh is None or pid is None:
        raise Hl7Error("missing MSH or PID segment")
    kind = _field(msh, 8).split("^")[0:2]
    kind_s = "^".join(kind)
    if kind_s not in ("ADT^A01", "ORU^R01"):
        raise Hl7Error(f"unsupported message type {kind_s or 'empty'}")
    control_id = _field(msh, 9)
    mrn = _field(pid, 3).split("^")[0]
    if not control_id or not mrn:
        raise Hl7Error("control id and MRN are required")
    name = _field(pid, 5).split("^")
    when = _field(msh, 6)
    if len(when) < 8 or not when[:8].isdigit():
        raise Hl7Error("bad message timestamp")
    code = value = unit = ""
    if kind_s == "ORU^R01":
        obx = segs.get("OBX")
        if obx is None:
            raise Hl7Error("ORU without OBX")
        code = _field(obx, 3).split("^")[0]
        value = _field(obx, 5)
        unit = _field(obx, 6)
        if not code or not value:
            raise Hl7Error("OBX needs a code and a value")
    return Record(
        control_id=control_id,
        kind=kind_s,
        mrn=mrn,
        family=name[0],
        given=name[1] if len(name) > 1 else "",
        event_time=f"{when[:4]}-{when[4:6]}-{when[6:8]}",
        code=code,
        value=value,
        unit=unit,
    )
