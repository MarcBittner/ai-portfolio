"""Small HL7 v2 reader and a mirror of the ObjectScript transforms in iris/Cutover.

tests/test_parity.py holds this module to the output recorded from InterSystems IRIS.
"""

WARDS = {"4W": "4 WEST", "ICU2": "ICU", "ED1": "EMERGENCY"}
PRIORITIES = {"S": "STAT", "A": "ASAP", "R": "ROUTINE"}


class BadMessage(ValueError):
    pass


class Segment:
    def __init__(self, line: str):
        parts = line.split("|")
        self.name = parts[0]
        # MSH-1 is the field separator itself
        self.fields = [parts[0], "|", *parts[1:]] if self.name == "MSH" else parts

    def get(self, n: int) -> str:
        return self.fields[n] if n < len(self.fields) else ""

    def set(self, n: int, value: str) -> None:
        self.fields.extend([""] * (n + 1 - len(self.fields)))
        self.fields[n] = value

    def text(self) -> str:
        fields = [self.name, *self.fields[2:]] if self.name == "MSH" else self.fields
        return "|".join(fields).rstrip("|")


def parse(message: str) -> list[Segment]:
    lines = [ln for ln in message.replace("\r\n", "\r").replace("\n", "\r").split("\r") if ln.strip()]
    if not lines or not lines[0].startswith("MSH|^~\\&|"):
        raise BadMessage("An HL7 v2 message must start with MSH|^~\\&|")
    segments = [Segment(ln) for ln in lines]
    for s in segments:
        if len(s.name) != 3 or not s.name.isalnum():
            raise BadMessage(f"Not a segment: {s.name[:20]!r}")
    return segments


def text(segments: list[Segment]) -> str:
    return "\r".join(s.text() for s in segments)


def _first(segments: list[Segment], name: str) -> Segment:
    for s in segments:
        if s.name == name:
            return s
    raise BadMessage(f"This feed needs a {name} segment")


def _adt(source, target, fixes):
    pid = _first(target, "PID")
    ids = pid.get(3).split("~")
    mrn = ids[0]
    if "mrn" in fixes:
        for candidate in ids:
            parts = candidate.split("^")
            if len(parts) > 4 and parts[4] == "MR":
                mrn = candidate
    pid.set(3, mrn)
    if "ward" in fixes:
        pv1 = _first(target, "PV1")
        parts = pv1.get(3).split("^")
        parts[0] = WARDS.get(parts[0], parts[0])
        pv1.set(3, "^".join(parts))


def _oru(source, target, fixes):
    if "flags" not in fixes:
        for s in target:
            if s.name == "OBX":
                s.set(8, "")
    if "notes" not in fixes:
        target[:] = [s for s in target if s.name != "NTE"]


def _orm(source, target, fixes):
    orc, obr = _first(source, "ORC"), _first(source, "OBR")
    out = _first(target, "OBR")
    timing = orc.get(7).split("^")
    if "priority" in fixes and len(timing) > 5:
        timing[5] = PRIORITIES.get(timing[5], timing[5])
    out.set(27, "^".join(timing))
    if "provider" in fixes and not obr.get(16):
        out.set(16, orc.get(12))


TRANSFORMS = {"Cutover.AdtToBedBoard": _adt, "Cutover.LabResultToChart": _oru, "Cutover.OrderToRadiology": _orm}


def transform(name: str, message: str, fixes) -> str:
    source, target = parse(message), parse(message)
    target[0].set(3, "HEALTHCONNECT")
    TRANSFORMS[name](source, target, set(fixes))
    return text(target)
