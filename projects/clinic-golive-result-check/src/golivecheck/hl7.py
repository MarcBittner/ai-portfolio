"""The few HL7 v2 fields a lab result needs."""


class BadMessage(ValueError):
    pass


def parse(text: str) -> dict:
    lines = [ln for ln in text.replace("\r\n", "\r").replace("\n", "\r").split("\r") if ln.strip()]
    if not lines or not lines[0].startswith("MSH|^~\\&|"):
        raise BadMessage("MSH: the message must start with MSH|^~\\&|")
    segments: dict[str, list[list[str]]] = {}
    for line in lines:
        parts = line.strip().split("|")
        segments.setdefault(parts[0], []).append(parts)

    def one(name: str) -> list[str]:
        found = segments.get(name, [])
        if len(found) != 1:
            raise BadMessage(f"{name}: expected one {name} segment, found {len(found)}")
        return found[0]

    def field(seg: list[str], n: int, label: str, required: bool = True, component: int = 0) -> str:
        parts = seg[n].split("^") if n < len(seg) else [""]
        value = parts[component].strip() if component < len(parts) else ""
        if required and not value:
            raise BadMessage(f"{label}: this field is empty")
        return value

    msh, pid, obr, obx = one("MSH"), one("PID"), one("OBR"), one("OBX")
    # MSH-1 is the separator itself, so MSH field n sits at index n-1.
    if field(msh, 8, "MSH-9 message type") != "ORU":
        raise BadMessage("MSH-9 message type: only lab results (ORU) are read here")
    raw = field(obx, 5, "OBX-5 value")
    try:
        value = float(raw)
    except ValueError:
        raise BadMessage(f"OBX-5 value: {raw[:20]!r} is not a number") from None
    if value != value or abs(value) > 1e9:
        raise BadMessage("OBX-5 value: not a usable number")
    return {
        "control_id": field(msh, 9, "MSH-10 control id"),
        "mrn": field(pid, 3, "PID-3 patient number"),
        "order_no": field(obr, 3, "OBR-3 order number"),
        "clinician": field(obr, 16, "OBR-16 ordering clinician", required=False),
        "code": field(obx, 3, "OBX-3 test code"),
        "value": value,
        "unit": field(obx, 6, "OBX-6 unit", required=False),
        "flag": field(obx, 8, "OBX-8 flag", required=False).upper(),
        "status": field(obx, 11, "OBX-11 status", required=False).upper() or "F",
    }


def build(control_id: str, mrn: str, order_no: str, clinician: str, code: str, value: str, unit: str, flag: str, status: str) -> str:
    return "\n".join(
        [
            f"MSH|^~\\&|LAB|LAKESIDE|INBOX|HUB|202611020800||ORU^R01|{control_id}|P|2.5.1",
            f"PID|1||{mrn}^^^LAKESIDE^MR",
            f"OBR|1||{order_no}|PANEL|||||||||||||{clinician}",
            f"OBX|1|NM|{code}||{value}|{unit}||{flag}|||{status}",
        ]
    )
